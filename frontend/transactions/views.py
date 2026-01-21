from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from .models import Transaction


@login_required
def transaction_list(request):
    """Danh sách giao dịch ngân hàng"""
    transactions = Transaction.objects.filter(user=request.user).order_by('-transaction_date')
    
    # Filter theo loại giao dịch
    selected_type = request.GET.get('type', '')
    if selected_type in ['IN', 'OUT']:
        transactions = transactions.filter(transaction_type=selected_type)
    
    # Search theo ID hoặc nội dung
    search_query = request.GET.get('search', '').strip()
    if search_query:
        transactions = transactions.filter(
            Q(transaction_id__icontains=search_query) | Q(content__icontains=search_query)
        )
    
    # Phân trang
    paginator = Paginator(transactions, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'page_obj': page_obj,
        'transactions': page_obj,
        'selected_type': selected_type,
        'search_query': search_query,
    }
    
    # HTMX request -> return partial template only
    if request.headers.get('HX-Request'):
        return render(request, 'transactions/_content.html', context)
    
    return render(request, 'transactions/list.html', context)

