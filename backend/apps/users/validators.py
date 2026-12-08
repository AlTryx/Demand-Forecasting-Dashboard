import re

from django.core.exceptions import ValidationError

REQUIREMENTS = (
    (r"[A-Z]", "Password must include a capital letter"),
    (r"[0-9]", "Password must include a number"),
    (r"[!@#$%^&*()_+=-]", "Password must include a special character"),
)


class CharacterClassValidator:
    def validate(self, password, user=None):
        errors = [message for pattern, message in REQUIREMENTS if not re.search(pattern, password)]
        if errors:
            raise ValidationError(errors)

    def get_help_text(self):
        return "Your password needs a capital letter, a number and a special character."
