from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction

from .models import BookModel
from .models import BorrowModel


class BookUnavailable(Exception):
    pass


def send_email_borrow_books(borrow_ids):
    borrows = BorrowModel.objects.filter(pk__in=borrow_ids).select_related('member', 'book')
    book_titles = '; '.join(borrow.book.title for borrow in borrows)

    send_mail(
        subject='Books Borrowed',
        from_email=settings.DEFAULT_FROM_EMAIL,
        message=f'Books Borrowed by {borrows[0].member}:\n {book_titles}',
        recipient_list=settings.LIBRARIANS_EMAILS,
    )

@transaction.atomic
def issue_books(member, books, library, due_date):
    # BookModel.objects.select_for_update().filter(pk__in=books)
    list(BookModel.objects.select_for_update().filter(pk__in=[book.pk for book in books]))
    borrows = []
    errors = []
    for book in books:
        if BorrowModel.objects.filter(book=book, returned_date__isnull=True).exists():
            errors.append(f'Book {book} has already been issued')
        else:
            borrows.append(BorrowModel.objects.create(
                member=member,
                book=book,
                library=library,
                due_date=due_date,
            ))
    if errors:
        raise BookUnavailable(', '.join(errors))
    borrow_ids = [item.pk for item in borrows]
    transaction.on_commit(lambda: send_email_borrow_books(borrow_ids))
    return borrows
