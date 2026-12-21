from django.urls import path
from .views import ChatHistoryView, AskView, ClearChatView

urlpatterns = [
    path("history/", ChatHistoryView.as_view(), name="chat-history"),
    path("ask/", AskView.as_view(), name="chat-ask"),
    path("clear/", ClearChatView.as_view(), name="chat-clear"),
]
