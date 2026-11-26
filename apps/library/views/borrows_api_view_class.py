from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework.utils import timezone
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.generics import get_object_or_404, ListAPIView
from rest_framework import status

from apps.library.models import BorrowModel
from apps.library.serializers import BorrowSerializer
from apps.library.services import issue_books, BookUnavailable
from serializers.borrows import IssueBookSerializer, BorrowsSerializer


class BorrowListCreateAPIView(APIView):
    STATUSES = ['returned', 'overdue', 'holding']

    def get(self, request):

        params = request.query_params
        today = timezone.datetime.now().date()

        borrows = (BorrowModel.objects
                   .select_related('member', 'book', 'library')
                   .prefetch_related('book__authors')
                   )

        if status_ := params.get('status'):
            status_ = status_.strip().lower()
            if status_ not in self.STATUSES:
                raise ValidationError({'status': f'Available statuses are {self.STATUSES}'})

            if status_ == 'returned':
                borrows = borrows.filter(returned_date__isnull=False)
            elif status_ == 'overdue':
                borrows = borrows.filter(returned_date__isnull=True, due_date__lt=today)
            else:
                borrows = borrows.filter(returned_date__isnull=True, due_date__gte=today)

        if member := params.get('member'):
            borrows = borrows.filter(member__email=member)


        serializer = BorrowSerializer(borrows, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class MyBorrowsListAPIView(ListAPIView):
    serializer_class = BorrowSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return (BorrowModel.objects.filter(member=self.request.user)
                .select_related('book', 'library')
                .order_by('due_date')
                )


class IssuesBookAPIView(APIView):

    def post(self, request):
        serializer = IssueBookSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            borrows = issue_books(**serializer.validated_data)
        except BookUnavailable as e:
            return Response({'detail': str(e)}, status=status.HTTP_409_CONFLICT)
        return Response(BorrowsSerializer(borrows, many=True).data, status=status.HTTP_201_CREATED)







