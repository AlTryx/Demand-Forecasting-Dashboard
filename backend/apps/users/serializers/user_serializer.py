from rest_framework import serializers
from django.contrib.auth import get_user_model

class UserSerializer(serializers.ModelSerializer):
    currency = serializers.ChoiceField(choices=("EUR", "USD"))
    horizon_days = serializers.IntegerField(required=False)

    class Meta:
        model = get_user_model()
        fields = (
            'id', 'email', 'first_name', 'last_name',
            'currency', 'horizon_days', 'stockout_alerts', 'weekly_digest', 'live_stream',
        )

    def validate_horizon_days(self, value):
        if value != 7:
            raise serializers.ValidationError("Forecast horizon must be 7 days.")
        return 7