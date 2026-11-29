from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from core.utils import get_user_shop
from .models import Sale, Customer
from .forms import CustomerForm, CreditPaymentForm


@login_required
def sale_receipt_view(request, receipt_number):
    shop = get_user_shop(request.user)

    sale = get_object_or_404(
        Sale.objects
        .select_related("customer", "shop")
        .prefetch_related("items__product"),
        receipt_number=receipt_number,
        shop=shop
    )

    return render(request, 'sales/receipt.html', {
        'sale': sale
    })


@login_required
def customer_list(request):
    shop = get_user_shop(request.user)

    customers = Customer.objects.filter(shop=shop).order_by('name')

    return render(request, 'sales/customer_list.html', {
        'customers': customers,
    })


@login_required
def customer_create(request):
    shop = get_user_shop(request.user)

    if request.method == "POST":
        form = CustomerForm(request.POST)

        if form.is_valid():
            customer = form.save(commit=False)
            customer.shop = shop
            customer.save()

            return redirect('customer_detail', pk=customer.pk)

    else:
        form = CustomerForm()

    return render(request, 'sales/customer_create.html', {
        'form': form,
    })


@login_required
def customer_detail(request, pk):
    shop = get_user_shop(request.user)

    customer = get_object_or_404(
        Customer,
        pk=pk,
        shop=shop
    )

    sales = (
        customer.sales
        .prefetch_related("items")
        .order_by("-created_at")
    )
    payments = customer.credit_payments.order_by("-created_at")

    total_credit_sales = customer.total_credit_sales()
    total_payments = customer.total_payments()

    context = {
        'customer': customer,
        'sales': sales,
        'payments': payments,
        'total_credit_sales': total_credit_sales,
        'total_payments': total_payments,
        'outstanding': total_credit_sales - total_payments,
    }

    return render(request, 'sales/customer_detail.html', context)


@login_required
def add_payment(request, pk):
    shop = get_user_shop(request.user)

    customer = get_object_or_404(
        Customer,
        pk=pk,
        shop=shop
    )

    if request.method == "POST":
        form = CreditPaymentForm(request.POST, customer=customer)

        if form.is_valid():
            payment = form.save(commit=False)
            payment.customer = customer
            payment.save()

            messages.success(
                request,
                f"Payment of KES {payment.amount} recorded for {customer.name}."
            )

            return redirect('customer_detail', pk=customer.pk)

    else:
        form = CreditPaymentForm(customer=customer)

    return render(request, 'sales/add_payment.html', {
        'customer': customer,
        'form': form,
        'outstanding': customer.outstanding_balance(),
    })