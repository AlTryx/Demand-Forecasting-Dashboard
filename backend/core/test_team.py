import datetime

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.businesses.models import Business, Invitation
from apps.products.models import Product
from apps.users.models import BusinessUser, User


def make_user(name, business=None, role=None):
    user = User.objects.create_user(
        username=name, email=f"{name}@example.com", password="pass12345!", first_name=name.title(), last_name="X"
    )
    if business is not None:
        BusinessUser.objects.create(user=user, business=business, role=role)
        user.active_business = business
        user.save(update_fields=["active_business"])
    return user


def api(user=None):
    client = APIClient()
    if user is not None:
        client.force_authenticate(user)
    return client


class TeamTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.shop = Business.objects.create(name="Shop")
        cls.owner = make_user("olivia", cls.shop, BusinessUser.Roles.OWNER)
        cls.shop.owner = BusinessUser.objects.get(user=cls.owner)
        cls.shop.save()
        cls.manager = make_user("mark", cls.shop, BusinessUser.Roles.MANAGER)
        cls.employee = make_user("emma", cls.shop, BusinessUser.Roles.EMPLOYEE)
        cls.other_shop = Business.objects.create(name="Other")
        cls.stranger = make_user("sam", cls.other_shop, BusinessUser.Roles.OWNER)

    def membership(self, user, business=None):
        return BusinessUser.objects.get(user=user, business=business or self.shop)


class MemberRoleTests(TeamTestCase):
    def test_only_owner_and_manager_can_list_members(self):
        self.assertEqual(api(self.owner).get("/api/businesses/members/").status_code, 200)
        self.assertEqual(api(self.manager).get("/api/businesses/members/").status_code, 200)
        self.assertEqual(api(self.employee).get("/api/businesses/members/").status_code, 403)

    def test_list_shows_every_member_of_this_shop_only(self):
        response = api(self.owner).get("/api/businesses/members/")
        self.assertEqual({row["email"] for row in response.json()}, {"olivia@example.com", "mark@example.com", "emma@example.com"})

    def test_only_owner_can_change_role_suspend_or_remove(self):
        target = self.membership(self.employee)
        for user in (self.manager, self.employee):
            client = api(user)
            self.assertEqual(client.patch(f"/api/businesses/members/{target.id}/", {"role": "manager"}, format="json").status_code, 403)
            self.assertEqual(client.post(f"/api/businesses/members/{target.id}/suspend/").status_code, 403)
            self.assertEqual(client.post(f"/api/businesses/members/{target.id}/reactivate/").status_code, 403)
            self.assertEqual(client.delete(f"/api/businesses/members/{target.id}/").status_code, 403)

    def test_owner_changes_a_role(self):
        target = self.membership(self.employee)
        response = api(self.owner).patch(f"/api/businesses/members/{target.id}/", {"role": "manager"}, format="json")
        self.assertEqual(response.status_code, 200)
        target.refresh_from_db()
        self.assertEqual(target.role, "manager")

    def test_owner_cannot_make_someone_an_owner(self):
        target = self.membership(self.employee)
        response = api(self.owner).patch(f"/api/businesses/members/{target.id}/", {"role": "owner"}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_owner_cannot_act_on_themselves(self):
        own = self.membership(self.owner)
        client = api(self.owner)
        self.assertEqual(client.patch(f"/api/businesses/members/{own.id}/", {"role": "employee"}, format="json").status_code, 403)
        self.assertEqual(client.post(f"/api/businesses/members/{own.id}/suspend/").status_code, 403)
        self.assertEqual(client.delete(f"/api/businesses/members/{own.id}/").status_code, 403)
        own.refresh_from_db()
        self.assertEqual(own.role, "owner")

    def test_suspended_member_loses_access_and_can_get_it_back(self):
        target = self.membership(self.employee)
        owner = api(self.owner)
        self.assertEqual(owner.post(f"/api/businesses/members/{target.id}/suspend/").status_code, 200)
        self.employee.refresh_from_db()
        self.assertIsNone(self.employee.active_business_id)
        self.assertEqual(api(self.employee).get("/api/products/").status_code, 403)
        self.assertEqual(api(self.employee).get("/api/businesses/").json(), [])
        self.assertEqual(owner.post(f"/api/businesses/members/{target.id}/suspend/").status_code, 400)
        self.assertEqual(owner.post(f"/api/businesses/members/{target.id}/reactivate/").status_code, 200)
        self.assertEqual(len(api(self.employee).get("/api/businesses/").json()), 1)

    def test_suspended_member_cannot_switch_back_into_the_business(self):
        target = self.membership(self.employee)
        api(self.owner).post(f"/api/businesses/members/{target.id}/suspend/")
        response = api(self.employee).post(f"/api/businesses/{self.shop.id}/activate/")
        self.assertEqual(response.status_code, 404)

    def test_suspended_member_moves_to_their_other_business(self):
        BusinessUser.objects.create(user=self.employee, business=self.other_shop, role="employee")
        target = self.membership(self.employee)
        api(self.owner).post(f"/api/businesses/members/{target.id}/suspend/")
        self.employee.refresh_from_db()
        self.assertEqual(self.employee.active_business_id, self.other_shop.id)

    def test_removed_member_is_gone(self):
        target = self.membership(self.employee)
        self.assertEqual(api(self.owner).delete(f"/api/businesses/members/{target.id}/").status_code, 204)
        self.assertFalse(BusinessUser.objects.filter(pk=target.pk).exists())
        self.employee.refresh_from_db()
        self.assertIsNone(self.employee.active_business_id)

    def test_member_of_another_shop_is_not_found(self):
        foreign = self.membership(self.stranger, self.other_shop)
        client = api(self.owner)
        self.assertEqual(client.patch(f"/api/businesses/members/{foreign.id}/", {"role": "manager"}, format="json").status_code, 404)
        self.assertEqual(client.post(f"/api/businesses/members/{foreign.id}/suspend/").status_code, 404)
        self.assertEqual(client.delete(f"/api/businesses/members/{foreign.id}/").status_code, 404)
        foreign.refresh_from_db()
        self.assertEqual(foreign.role, "owner")

    def test_users_without_a_business_are_refused(self):
        nobody = make_user("nobody")
        client = api(nobody)
        self.assertEqual(client.get("/api/businesses/members/").status_code, 403)
        self.assertEqual(client.get("/api/businesses/invitations/").status_code, 403)
        self.assertEqual(client.patch("/api/businesses/current/", {"name": "X"}, format="json").status_code, 403)


class InvitationTests(TeamTestCase):
    def invite(self, user, email="new@example.com", role="employee"):
        return api(user).post("/api/businesses/invitations/", {"email": email, "role": role}, format="json")

    def test_owner_and_manager_can_invite_but_employee_cannot(self):
        self.assertEqual(self.invite(self.owner).status_code, 201)
        self.assertEqual(self.invite(self.manager, "b@example.com").status_code, 201)
        self.assertEqual(self.invite(self.employee, "c@example.com").status_code, 403)

    def test_manager_cannot_invite_a_manager(self):
        self.assertEqual(self.invite(self.manager, role="manager").status_code, 403)
        self.assertEqual(self.invite(self.owner, role="manager").status_code, 201)

    def test_owner_role_cannot_be_invited(self):
        self.assertEqual(self.invite(self.owner, role="owner").status_code, 400)

    def test_email_is_lowercased_and_token_issued(self):
        response = self.invite(self.owner, "  New@Example.COM ")
        self.assertEqual(response.json()["email"], "new@example.com")
        self.assertGreaterEqual(len(response.json()["token"]), 32)

    def test_existing_member_cannot_be_invited(self):
        self.assertEqual(self.invite(self.owner, "EMMA@example.com").status_code, 400)

    def test_second_pending_invite_for_the_same_email_is_refused(self):
        self.invite(self.owner)
        self.assertEqual(self.invite(self.owner).status_code, 400)

    def test_expired_invite_can_be_replaced(self):
        first = self.invite(self.owner).json()
        Invitation.objects.filter(pk=first["id"]).update(expires_at=timezone.now() - datetime.timedelta(minutes=1))
        second = self.invite(self.owner)
        self.assertEqual(second.status_code, 201)
        self.assertEqual(Invitation.objects.get(pk=first["id"]).status, "revoked")

    def test_list_shows_pending_invites_of_this_shop_only(self):
        self.invite(self.owner, "mine@example.com")
        Invitation.objects.create(business=self.other_shop, email="theirs@example.com", role="employee")
        emails = [row["email"] for row in api(self.manager).get("/api/businesses/invitations/").json()]
        self.assertEqual(emails, ["mine@example.com"])
        self.assertEqual(api(self.employee).get("/api/businesses/invitations/").status_code, 403)

    def test_revoke_stops_the_link_working(self):
        created = self.invite(self.owner).json()
        self.assertEqual(api(self.manager).delete(f"/api/businesses/invitations/{created['id']}/").status_code, 204)
        newcomer = make_user("new")
        response = api(newcomer).post("/api/businesses/invitations/accept/", {"token": created["token"]}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_cannot_revoke_another_shops_invitation(self):
        foreign = Invitation.objects.create(business=self.other_shop, email="x@example.com", role="employee")
        self.assertEqual(api(self.owner).delete(f"/api/businesses/invitations/{foreign.id}/").status_code, 404)
        foreign.refresh_from_db()
        self.assertEqual(foreign.status, "pending")

    def test_preview_needs_no_login_and_hides_nothing_secret(self):
        created = self.invite(self.owner, "new@example.com", "manager").json()
        response = api().get("/api/businesses/invitations/preview/", {"token": created["token"]})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["business_name"], "Shop")
        self.assertEqual(response.json()["role"], "manager")
        self.assertNotIn("token", response.json())

    def test_preview_of_unknown_token_is_not_found(self):
        self.assertEqual(api().get("/api/businesses/invitations/preview/", {"token": "nope"}).status_code, 404)
        self.assertEqual(api().get("/api/businesses/invitations/preview/").status_code, 404)

    def test_accept_creates_membership_and_switches_business(self):
        created = self.invite(self.owner, "new@example.com", "manager").json()
        newcomer = make_user("new")
        response = api(newcomer).post("/api/businesses/invitations/accept/", {"token": created["token"]}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["role"], "manager")
        newcomer.refresh_from_db()
        self.assertEqual(newcomer.active_business_id, self.shop.id)
        self.assertEqual(self.membership(newcomer).role, "manager")
        self.assertEqual(Invitation.objects.get(pk=created["id"]).status, "accepted")
        self.assertEqual(api(newcomer).get("/api/products/").status_code, 200)

    def test_accept_twice_is_refused(self):
        created = self.invite(self.owner, "new@example.com").json()
        newcomer = make_user("new")
        body = {"token": created["token"]}
        api(newcomer).post("/api/businesses/invitations/accept/", body, format="json")
        self.assertEqual(api(newcomer).post("/api/businesses/invitations/accept/", body, format="json").status_code, 400)

    def test_accept_with_the_wrong_account_is_refused(self):
        created = self.invite(self.owner, "new@example.com").json()
        response = api(self.stranger).post("/api/businesses/invitations/accept/", {"token": created["token"]}, format="json")
        self.assertEqual(response.status_code, 403)
        self.assertFalse(BusinessUser.objects.filter(user=self.stranger, business=self.shop).exists())

    def test_accept_expired_is_refused(self):
        created = self.invite(self.owner, "new@example.com").json()
        Invitation.objects.filter(pk=created["id"]).update(expires_at=timezone.now() - datetime.timedelta(minutes=1))
        newcomer = make_user("new")
        response = api(newcomer).post("/api/businesses/invitations/accept/", {"token": created["token"]}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertFalse(BusinessUser.objects.filter(user=newcomer).exists())

    def test_accept_needs_login_and_a_real_token(self):
        self.assertEqual(api().post("/api/businesses/invitations/accept/", {"token": "x"}, format="json").status_code, 401)
        newcomer = make_user("new")
        self.assertEqual(api(newcomer).post("/api/businesses/invitations/accept/", {"token": "x"}, format="json").status_code, 404)

    def test_suspended_member_cannot_rejoin_through_a_new_invitation(self):
        api(self.owner).post(f"/api/businesses/members/{self.membership(self.employee).id}/suspend/")
        Invitation.objects.create(business=self.shop, email="emma@example.com", role="manager", token="t" * 40)
        response = api(self.employee).post("/api/businesses/invitations/accept/", {"token": "t" * 40}, format="json")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.membership(self.employee).status, "suspended")
        self.assertEqual(self.membership(self.employee).role, "employee")


class CurrentBusinessTests(TeamTestCase):
    def test_owner_renames(self):
        response = api(self.owner).patch("/api/businesses/current/", {"name": "New name"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["name"], "New name")
        self.shop.refresh_from_db()
        self.assertEqual(self.shop.name, "New name")

    def test_rename_rejects_empty_and_too_long_names(self):
        client = api(self.owner)
        self.assertEqual(client.patch("/api/businesses/current/", {"name": "  "}, format="json").status_code, 400)
        self.assertEqual(client.patch("/api/businesses/current/", {"name": "x" * 31}, format="json").status_code, 400)

    def test_manager_and_employee_cannot_rename_or_delete(self):
        for user in (self.manager, self.employee):
            client = api(user)
            self.assertEqual(client.patch("/api/businesses/current/", {"name": "Hijack"}, format="json").status_code, 403)
            self.assertEqual(client.delete("/api/businesses/current/", {"confirm_name": "Shop"}, format="json").status_code, 403)
        self.shop.refresh_from_db()
        self.assertEqual(self.shop.name, "Shop")

    def test_rename_only_touches_the_active_business(self):
        api(self.owner).patch("/api/businesses/current/", {"name": "Renamed"}, format="json")
        self.other_shop.refresh_from_db()
        self.assertEqual(self.other_shop.name, "Other")

    def test_delete_needs_the_exact_name(self):
        client = api(self.owner)
        self.assertEqual(client.delete("/api/businesses/current/", {}, format="json").status_code, 400)
        self.assertEqual(client.delete("/api/businesses/current/", {"confirm_name": "shop"}, format="json").status_code, 400)
        self.assertTrue(Business.objects.filter(pk=self.shop.pk).exists())

    def test_delete_removes_the_business_its_data_and_memberships(self):
        Product.objects.create(business=self.shop, name="Tea", category="Drinks", price=2, current_stock=1)
        response = api(self.owner).delete("/api/businesses/current/", {"confirm_name": "Shop"}, format="json")
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Business.objects.filter(pk=self.shop.pk).exists())
        self.assertFalse(Product.objects.filter(name="Tea").exists())
        self.assertFalse(BusinessUser.objects.filter(business_id=self.shop.pk).exists())
        self.assertTrue(Business.objects.filter(pk=self.other_shop.pk).exists())
        self.employee.refresh_from_db()
        self.assertIsNone(self.employee.active_business_id)

    def test_delete_moves_the_owner_to_another_business_they_belong_to(self):
        BusinessUser.objects.create(user=self.owner, business=self.other_shop, role="employee")
        api(self.owner).delete("/api/businesses/current/", {"confirm_name": "Shop"}, format="json")
        self.owner.refresh_from_db()
        self.assertEqual(self.owner.active_business_id, self.other_shop.id)
