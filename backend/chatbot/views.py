from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import ChatMessage
from .serializers import ChatMessageSerializer, AskSerializer
from .services.rag_engine import answer_question


class ChatHistoryView(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = ChatMessageSerializer

    def get_queryset(self):
        return ChatMessage.objects.filter(user=self.request.user)


class AskView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = AskSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        question = serializer.validated_data["question"]

        history_qs = ChatMessage.objects.filter(user=request.user).order_by("-created_at")[:12]
        chat_history = [
            {"role": m.role, "content": m.content} for m in reversed(list(history_qs))
        ]

        ChatMessage.objects.create(user=request.user, role="user", content=question)

        result = answer_question(request.user, question, chat_history=chat_history)

        assistant_msg = ChatMessage.objects.create(
            user=request.user, role="assistant", content=result["answer"]
        )

        return Response(
            {
                "answer": result["answer"],
                "mode": result["mode"],
                "sources_used": result["sources_used"],
                "message": ChatMessageSerializer(assistant_msg).data,
            },
            status=status.HTTP_200_OK,
        )


class ClearChatView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def delete(self, request):
        ChatMessage.objects.filter(user=request.user).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
