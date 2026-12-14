from django.db import transaction
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import generics, permissions, serializers
from rest_framework.response import Response

from apps.stores.api.views import public_stores
from apps.stores.models import Store, StoreOperatingHour

from .views import owned_businesses


class OperatingDaySerializer(serializers.Serializer):
    weekday = serializers.ChoiceField(choices=StoreOperatingHour.Weekday.choices)
    opens_at = serializers.TimeField(allow_null=True)
    closes_at = serializers.TimeField(allow_null=True)
    is_closed = serializers.BooleanField()

    def validate(self, data):
        opens, closes = data["opens_at"], data["closes_at"]
        if data["is_closed"]:
            if opens is not None or closes is not None:
                raise serializers.ValidationError("Remove times for closed days.")
        elif opens is None or closes is None or opens == closes:
            raise serializers.ValidationError("Open days need two different opening and closing times.")
        return data


class OperatingHoursSerializer(serializers.Serializer):
    hours = OperatingDaySerializer(many=True, max_length=7)

    def validate_hours(self, hours):
        if len({day["weekday"] for day in hours}) != len(hours):
            raise serializers.ValidationError("Each weekday may appear only once.")
        return hours


class PublicOperatingHours(generics.GenericAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = OperatingHoursSerializer

    @extend_schema(responses=OperatingHoursSerializer)
    def get(self, request, slug):
        store = get_object_or_404(public_stores(), slug=slug)
        return Response(self.get_serializer({"hours": store.operating_hours.all()}).data)


class OwnedOperatingHours(generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = OperatingHoursSerializer

    @extend_schema(responses=OperatingHoursSerializer)
    def get(self, request, pk):
        store = get_object_or_404(owned_businesses(request.user), pk=pk)
        return Response(self.get_serializer({"hours": store.operating_hours.all()}).data)

    @extend_schema(responses=OperatingHoursSerializer)
    @transaction.atomic
    def put(self, request, pk):
        store = get_object_or_404(owned_businesses(request.user).select_for_update(of=("self",)), pk=pk)
        if store.directory_review_state == Store.DirectoryReviewState.SUBMITTED:
            raise serializers.ValidationError("This profile is under review. Wait for a decision before editing.")
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        hours = serializer.validated_data["hours"]
        store.operating_hours.exclude(weekday__in=[day["weekday"] for day in hours]).delete()
        for day in hours:
            store.operating_hours.update_or_create(weekday=day["weekday"], defaults=day)
        return Response(self.get_serializer({"hours": store.operating_hours.all()}).data)
