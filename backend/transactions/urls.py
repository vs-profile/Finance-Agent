from rest_framework.routers import DefaultRouter
from .views import TransactionViewSet, AlertViewSet

router = DefaultRouter()
# NOTE: register "alerts" BEFORE the empty-prefix transaction routes, otherwise
# the transaction detail route's `pk` regex would greedily match "alerts" first.
router.register("alerts", AlertViewSet, basename="alert")
router.register("", TransactionViewSet, basename="transaction")

urlpatterns = router.urls
