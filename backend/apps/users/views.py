from dataclasses import asdict

from django.utils.translation import gettext as _
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.users.serializers import (
    ProfileSubmitSerializer,
    ProfileVersionSerializer,
    RegisterSerializer,
    UserSerializer,
)
from apps.users.services import QUESTIONNAIRE, ProfileMapper, ProfileService
from apps.users.use_cases import CreateDemoUserUseCase, RegisterUserInput, RegisterUserUseCase


def _auth_payload(output) -> dict:
    return {
        "access": output.access,
        "refresh": output.refresh,
        "user": UserSerializer(output.user).data,
    }


class RegisterView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []

    def post(self, request: Request) -> Response:
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        output = RegisterUserUseCase().execute(RegisterUserInput(**serializer.validated_data))
        if not output.success:
            return Response({"error": output.error}, status=status.HTTP_400_BAD_REQUEST)
        return Response(_auth_payload(output), status=status.HTTP_201_CREATED)


class DemoLoginView(APIView):
    """Creates a fresh demo user with a seeded portfolio and returns tokens."""

    permission_classes = [AllowAny]
    authentication_classes: list = []

    def post(self, request: Request) -> Response:
        return Response(
            _auth_payload(CreateDemoUserUseCase().execute()), status=status.HTTP_201_CREATED
        )


class MeView(APIView):
    def get(self, request: Request) -> Response:
        return Response(UserSerializer(request.user).data)

    def patch(self, request: Request) -> Response:
        serializer = UserSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class QuestionnaireView(APIView):
    def get(self, request: Request) -> Response:
        return Response({"questions": QUESTIONNAIRE})


class ProfileView(APIView):
    def get(self, request: Request) -> Response:
        profile = ProfileService.current(request.user)
        if profile is None:
            return Response(
                {"error": _("The profile is not filled in yet.")}, status=status.HTTP_404_NOT_FOUND
            )
        return Response(ProfileVersionSerializer(profile).data)

    def post(self, request: Request) -> Response:
        serializer = ProfileSubmitSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        answers = serializer.validated_data["answers"]
        ok, error = ProfileMapper.validate(answers)
        if not ok:
            return Response({"error": error}, status=status.HTTP_400_BAD_REQUEST)
        profile = ProfileService().create_version(request.user, answers)
        return Response(ProfileVersionSerializer(profile).data, status=status.HTTP_201_CREATED)


class ProfilePreviewView(APIView):
    """Map answers without saving — the «ось як я вас зрозумів» card before confirming."""

    def post(self, request: Request) -> Response:
        serializer = ProfileSubmitSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        answers = serializer.validated_data["answers"]
        ok, error = ProfileMapper.validate(answers)
        if not ok:
            return Response({"error": error}, status=status.HTTP_400_BAD_REQUEST)
        params = ProfileMapper.map(answers)
        return Response(
            {**asdict(params), "label": params.label, "explanation": ProfileMapper.explain(params)}
        )


class ProfileVersionsView(APIView):
    def get(self, request: Request) -> Response:
        return Response(
            ProfileVersionSerializer(
                request.user.profile_versions.order_by("-version"), many=True
            ).data
        )
