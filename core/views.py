from decimal import Decimal
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Sum, Q

from .models import User, Category, Product, Lab, LabMember, OemRequest, Contribution, EquityHistory, Order, OrderItem, ProfitSettlement, ProfitPayout
from .forms import LabForm, ProductForm, OemRequestForm, ContributionForm, EquityApprovalForm, SignUpForm, LoginForm, UserProfileForm
from .services import EquityEngineService, ProfitSettlementEngineService

def home_view(request):
    """
    메인 홈 View (Professional Clean & Simple Feminine Beauty Lab)
    레이아웃 순서: 제품 판매 섹션(Shopping)을 R&D Lab 목록 섹션보다 위에 배치!
    """
    products = Product.objects.filter(is_active=True, is_approved_for_sale=True).order_by('-created_at')[:6]
    public_labs = Lab.objects.filter(is_public=True).order_by('-created_at')[:3]
    stats = {
        'total_labs': Lab.objects.filter(is_public=True).count(),
        'total_products': Product.objects.filter(is_active=True, is_approved_for_sale=True).count(),
        'total_contributions': Contribution.objects.filter(is_approved=True).count(),
    }
    return render(request, 'home.html', {
        'products': products,
        'labs': public_labs,
        'stats': stats,
    })


def shop_list_view(request):
    """
    쇼핑몰 & DIY 원료 상점 View (품질 & 안전성 승인 완료된 제품만 노출)
    """
    category_slug = request.GET.get('category')
    search_query = request.GET.get('q', '')

    products = Product.objects.filter(is_active=True, is_approved_for_sale=True)

    if category_slug:
        products = products.filter(category__slug=category_slug)
    if search_query:
        products = products.filter(Q(name__icontains=search_query) | Q(expected_effect__icontains=search_query))

    categories = Category.objects.all()

    return render(request, 'shop/index.html', {
        'products': products,
        'categories': categories,
        'selected_category': category_slug,
        'search_query': search_query,
    })


def product_detail_view(request, pk):
    """
    상품 상세 View (공개 레시피 및 기대 효과)
    """
    product = get_object_or_404(Product, pk=pk)
    related_products = Product.objects.filter(category=product.category, is_approved_for_sale=True).exclude(pk=product.pk)[:3]

    return render(request, 'shop/detail.html', {
        'product': product,
        'related_products': related_products,
    })


def lab_list_view(request):
    """
    오픈 R&D Virtual Lab 목록 View (공개 연구방만 표시)
    """
    status_filter = request.GET.get('status')
    labs = Lab.objects.filter(is_public=True).order_by('-created_at')

    if status_filter:
        labs = labs.filter(status=status_filter)

    return render(request, 'labs/list.html', {
        'labs': labs,
        'selected_status': status_filter,
    })


def lab_detail_view(request, pk):
    """
    Virtual Lab 상세 View
    """
    lab = get_object_or_404(Lab, pk=pk)
    
    is_member = request.user.is_authenticated and (lab.owner == request.user or lab.members.filter(user=request.user, status='APPROVED').exists() or request.user.is_admin_role())
    if not lab.is_public and not is_member:
        messages.error(request, "해당 연구방은 비공개(Private) 상태입니다. 소속 연구원 및 팀장만 접근할 수 있습니다.")
        return redirect('lab_list')

    approved_members = lab.members.filter(status='APPROVED')
    pending_members = lab.members.filter(status='PENDING')
    
    contributions = lab.contributions.all().order_by('-created_at')
    approved_contributions = lab.contributions.filter(is_approved=True)
    equity_histories = lab.equity_histories.all()
    oem_requests = lab.oem_requests.all().order_by('-created_at')
    lab_products = lab.products.all().order_by('-created_at')
    
    user_equity_summary = {}
    for c in approved_contributions:
        user_equity_summary[c.researcher] = user_equity_summary.get(c.researcher, Decimal('0.0')) + c.equity_share

    user_member_status = None
    if request.user.is_authenticated:
        m = lab.members.filter(user=request.user).first()
        if m:
            user_member_status = m.status

    equity_form = EquityApprovalForm()

    return render(request, 'labs/detail.html', {
        'lab': lab,
        'approved_members': approved_members,
        'pending_members': pending_members,
        'contributions': contributions,
        'equity_histories': equity_histories,
        'oem_requests': oem_requests,
        'lab_products': lab_products,
        'user_equity_summary': user_equity_summary,
        'total_assigned_equity': lab.get_total_assigned_equity(),
        'remaining_equity': lab.get_remaining_equity(),
        'user_member_status': user_member_status,
        'equity_form': equity_form,
    })


@login_required
def lab_create_view(request):
    if request.method == 'POST':
        form = LabForm(request.POST, request.FILES)
        if form.is_valid():
            lab = form.save(commit=False)
            lab.owner = request.user
            lab.save()

            if request.user.role == 'MEMBER':
                request.user.role = 'LEADER'
                request.user.save()

            messages.success(request, f"'{lab.title}' 연구방이 성공적으로 개설되었습니다. (연구팀장 권한 부여)")
            return redirect('lab_detail', pk=lab.pk)
    else:
        form = LabForm()

    return render(request, 'labs/create.html', {'form': form})


@login_required
def lab_toggle_public_view(request, pk):
    lab = get_object_or_404(Lab, pk=pk)
    if request.user != lab.owner and not request.user.is_admin_role():
        messages.error(request, "연구팀장만 연구방 공개 여부를 변경할 수 있습니다.")
        return redirect('lab_detail', pk=pk)

    lab.is_public = not lab.is_public
    lab.save()

    status_str = "공개(Public)" if lab.is_public else "비공개(Private)"
    messages.success(request, f"연구방이 '{status_str}' 상태로 변경되었습니다.")
    return redirect('lab_detail', pk=pk)


@login_required
def lab_join_view(request, pk):
    lab = get_object_or_404(Lab, pk=pk)
    if lab.owner == request.user:
        messages.warning(request, "자신의 연구방에는 참여 신청할 수 없습니다.")
        return redirect('lab_detail', pk=pk)

    existing = LabMember.objects.filter(lab=lab, user=request.user).first()
    if existing:
        messages.info(request, f"이미 신청 처리 상태입니다: {existing.get_status_display()}")
        return redirect('lab_detail', pk=pk)

    message_text = request.POST.get('message', '연구원으로 참여하여 아이디어 및 개발에 기여하고 싶습니다.')
    LabMember.objects.create(lab=lab, user=request.user, message=message_text, status='APPROVED')
    
    if request.user.role == 'MEMBER':
        request.user.role = 'RESEARCHER'
        request.user.save()

    messages.success(request, f"'{lab.title}' 연구방에 연구원으로 합류하였습니다.")
    return redirect('lab_detail', pk=lab.pk)


@login_required
def lab_member_manage_view(request, member_pk, action):
    member = get_object_or_404(LabMember, pk=member_pk)
    lab = member.lab

    if request.user != lab.owner and not request.user.is_admin_role():
        messages.error(request, "연구팀장만 멤버 신청을 관리할 수 있습니다.")
        return redirect('lab_detail', pk=lab.pk)

    if action == 'approve':
        member.status = 'APPROVED'
        member.save()
        if member.user.role == 'MEMBER':
            member.user.role = 'RESEARCHER'
            member.user.save()
        messages.success(request, f"'{member.user.username}' 님의 연구원 승인이 완료되었습니다.")
    elif action == 'reject':
        member.status = 'REJECTED'
        member.save()
        messages.info(request, f"'{member.user.username}' 님의 신청이 거절되었습니다.")

    return redirect('lab_detail', pk=lab.pk)


@login_required
def contribution_create_view(request, lab_pk):
    lab = get_object_or_404(Lab, pk=lab_pk)
    if request.method == 'POST':
        form = ContributionForm(request.POST)
        if form.is_valid():
            contribution = form.save(commit=False)
            contribution.lab = lab
            contribution.researcher = request.user
            contribution.save()
            messages.success(request, "연구실적 인정 요청이 제출되었습니다. 연구팀장의 검토 및 지분 승인을 기다립니다.")
            return redirect('lab_detail', pk=lab_pk)
    else:
        form = ContributionForm()

    return render(request, 'labs/contribution_form.html', {'form': form, 'lab': lab})


@login_required
def contribution_approve_view(request, pk):
    contribution = get_object_or_404(Contribution, pk=pk)
    lab = contribution.lab

    if request.user != lab.owner and not request.user.is_admin_role():
        messages.error(request, "연구팀장만 지분을 승인할 수 있습니다.")
        return redirect('lab_detail', pk=pk)

    if request.method == 'POST':
        form = EquityApprovalForm(request.POST)
        if form.is_valid():
            granted_equity = form.cleaned_data['equity_share']
            reason = form.cleaned_data['reason']
            try:
                EquityEngineService.approve_contribution(contribution, granted_equity, reason)
                messages.success(request, f"'{contribution.researcher.username}' 연구원에게 지분 {granted_equity}%가 정상 부여되고 무결성 이력에 기록되었습니다.")
            except Exception as e:
                messages.error(request, str(e))

    return redirect('lab_detail', pk=lab.pk)


@login_required
def oem_request_create_view(request, lab_pk):
    lab = get_object_or_404(Lab, pk=lab_pk)
    if request.user != lab.owner and not request.user.is_admin_role():
        messages.error(request, "연구팀장만 위탁제조를 의뢰할 수 있습니다.")
        return redirect('lab_detail', pk=lab_pk)

    if request.method == 'POST':
        form = OemRequestForm(request.POST)
        if form.is_valid():
            oem = form.save(commit=False)
            oem.lab = lab
            oem.requester = request.user
            oem.status = 'PENDING'
            oem.save()

            lab.status = 'OEM_REQUESTED'
            lab.save()

            messages.success(request, "대학 연구실에 위탁제조(OEM/ODM) 신청이 완료되었습니다. 산학 연구실 검토 후 안내됩니다.")
            return redirect('lab_detail', pk=lab_pk)
    else:
        form = OemRequestForm()

    return render(request, 'oem/request_form.html', {'form': form, 'lab': lab})


@login_required
def lab_request_sale_approval_view(request, pk):
    """
    연구팀장(Lab Owner)이 개발 완료된 완제품의 품질 & 안전성 판매 승인 요청 제출
    """
    lab = get_object_or_404(Lab, pk=pk)
    if request.user != lab.owner and not request.user.is_admin_role():
        messages.error(request, "연구팀장만 제품 판매 승인을 요청할 수 있습니다.")
        return redirect('lab_detail', pk=pk)

    lab.status = 'APPROVAL_REQUESTED'
    lab.save()

    # If product exists under lab, mark pending approval
    for prod in lab.products.all():
        prod.is_approved_for_sale = False
        prod.approval_status = 'PENDING'
        prod.save()

    messages.success(request, "대학 연구소(관리자)에 제품 품질 및 안전성 검증 판매 승인 요청이 성공적으로 제출되었습니다.")
    return redirect('lab_detail', pk=pk)


@login_required
def custom_admin_view(request):
    """
    시각화된 대학 연구소 / 플랫폼 관리자 대시보드 View
    (품질 & 안전성 테스트 및 판매 승인 관리 포함)
    """
    if not request.user.is_admin_role():
        messages.error(request, "전체 관리자(대학 연구소) 권한이 필요합니다.")
        return redirect('home')

    products = Product.objects.all().order_by('-created_at')
    pending_approval_products = Product.objects.filter(approval_status='PENDING').order_by('-created_at')
    oem_requests = OemRequest.objects.all().order_by('-created_at')
    users = User.objects.all().order_by('-date_joined')
    product_form = ProductForm()

    return render(request, 'admin/custom_manage.html', {
        'products': products,
        'pending_approval_products': pending_approval_products,
        'oem_requests': oem_requests,
        'users': users,
        'product_form': product_form,
    })


@login_required
def admin_product_create_view(request):
    if not request.user.is_admin_role():
        messages.error(request, "전체 관리자 권한이 필요합니다.")
        return redirect('home')

    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES)
        if form.is_valid():
            product = form.save(commit=False)
            product.is_approved_for_sale = True
            product.approval_status = 'APPROVED'
            product.save()
            messages.success(request, f"상품 '{product.name}'이(가) 승인 완료 상태로 성공적으로 등록되었습니다.")
        else:
            messages.error(request, f"상품 등록 실패: {form.errors}")

    return redirect('custom_admin')


@login_required
def admin_approve_product_sale_view(request, pk):
    """
    대학 연구소(Admin): 제품 품질 및 안전성 검증 테스트 후 최종 판매 승인 처리
    """
    if not request.user.is_admin_role():
        messages.error(request, "전체 관리자 권한이 필요합니다.")
        return redirect('home')

    product = get_object_or_404(Product, pk=pk)
    action = request.POST.get('action', 'approve')
    notes = request.POST.get('approval_notes', '대학 연구소 피부 자극 및 품질 안전성 검증 완료.')

    if action == 'approve':
        product.is_approved_for_sale = True
        product.approval_status = 'APPROVED'
        product.approval_notes = notes
        product.save()

        if product.lab:
            product.lab.status = 'COMMERCIALIZED'
            product.lab.save()

        messages.success(request, f"'{product.name}' 제품의 품질 및 안전성 검증이 완료되어 쇼핑몰 정식 판매 승인되었습니다.")
    elif action == 'reject':
        product.is_approved_for_sale = False
        product.approval_status = 'REJECTED'
        product.approval_notes = notes
        product.save()
        messages.warning(request, f"'{product.name}' 제품의 판매 승인이 반려되었습니다.")

    return redirect('custom_admin')


@login_required
def admin_oem_update_view(request, pk):
    oem = get_object_or_404(OemRequest, pk=pk)
    if not request.user.is_admin_role():
        messages.error(request, "전체 관리자 권한이 필요합니다.")
        return redirect('home')

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'issue_quote':
            oem.estimated_material_cost = Decimal(request.POST.get('material_cost', '0'))
            oem.estimated_production_cost = Decimal(request.POST.get('production_cost', '0'))
            oem.estimated_delivery = request.POST.get('delivery', '승인 후 14일')
            oem.admin_notes = request.POST.get('notes', '제조 레시피 검토 완료. 승인되었습니다.')
            oem.status = 'QUOTED'
            oem.save()
            oem.lab.status = 'OEM_APPROVED'
            oem.lab.save()
            messages.success(request, f"OEM #{oem.id} 견적이 성공적으로 발행되었습니다.")
        elif action == 'deliver_and_launch':
            oem.status = 'DELIVERED'
            oem.save()
            oem.lab.status = 'TESTING'
            oem.lab.save()

            cat = Category.objects.filter(slug='finished').first() or Category.objects.first()
            Product.objects.get_or_create(
                lab=oem.lab,
                defaults={
                    'category': cat,
                    'product_type': 'FINISHED',
                    'name': f"[연구소 직영] {oem.lab.title}",
                    'subtitle': oem.lab.target_effect,
                    'price': Decimal('38000'),
                    'cost_price': Decimal('8000'),
                    'oem_cost_per_unit': (oem.total_estimated_cost() / oem.batch_quantity) if oem.batch_quantity else Decimal('5000'),
                    'platform_fee_rate': Decimal('10.0'),
                    'stock': oem.batch_quantity,
                    'image': oem.lab.image,
                    'image_url': oem.lab.get_image_url(),
                    'recipe_details': oem.lab.recipe_info,
                    'expected_effect': oem.lab.description,
                    'is_approved_for_sale': False,
                    'approval_status': 'PENDING',
                }
            )
            messages.success(request, f"시제품 전달 완료! 완제품 품질/안전성 판매 승인 검토 단계에 진입하였습니다.")

    return redirect('custom_admin')


@login_required
def purchase_product_view(request, pk):
    product = get_object_or_404(Product, pk=pk)
    quantity = int(request.POST.get('quantity', 1))

    total_amount = product.price * quantity

    order = Order.objects.create(
        user=request.user,
        total_amount=total_amount,
        status='COMPLETED'
    )
    OrderItem.objects.create(
        order=order,
        product=product,
        quantity=quantity,
        unit_price=product.price
    )

    if product.lab:
        ProfitSettlementEngineService.process_order_settlement(order)
        messages.success(request, f"'{product.name}' {quantity}개 구매가 완료되었습니다. 해당 제품 R&D 연구원에게 수익이 내부 정산되었습니다.")
    else:
        messages.success(request, f"'{product.name}' {quantity}개 구매가 완료되었습니다.")

    return redirect('profile')


def signup_view(request):
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = SignUpForm(request.POST)
        if form.is_valid():
            username = form.cleaned_data['username']
            if User.objects.filter(username=username).exists():
                messages.error(request, f"이미 존재해 사용하는 아이디입니다: {username}")
            else:
                user = User.objects.create_user(
                    username=username,
                    email=form.cleaned_data['email'],
                    password=form.cleaned_data['password'],
                    role=form.cleaned_data['role'],
                    bio=form.cleaned_data.get('bio', ''),
                    bank_account=form.cleaned_data.get('bank_account', ''),
                )
                login(request, user)
                messages.success(request, f"환영합니다, {user.username}님! [{user.get_role_display()}] 권한으로 회원가입이 완료되었습니다.")
                return redirect('home')
    else:
        form = SignUpForm()

    return render(request, 'signup.html', {'form': form})


def login_view(request):
    next_url = request.GET.get('next', '/')
    if request.user.is_authenticated:
        return redirect(next_url)

    if request.method == 'POST':
        form = LoginForm(request.POST)
        if form.is_valid():
            username = form.cleaned_data['username']
            password = form.cleaned_data['password']
            user = authenticate(request, username=username, password=password)
            if user is not None:
                login(request, user)
                messages.success(request, f"{user.username}님, 환영합니다.")
                return redirect(next_url)
            else:
                messages.error(request, "아이디 또는 비밀번호가 일치하지 않습니다.")
    else:
        form = LoginForm()

    return render(request, 'login.html', {
        'form': form,
        'next_url': next_url,
    })


def logout_view(request):
    logout(request)
    messages.info(request, "로그아웃되었습니다.")
    return redirect('home')


@login_required
def profile_view(request):
    user = request.user
    my_labs = Lab.objects.filter(owner=user)
    joined_labs = LabMember.objects.filter(user=user, status='APPROVED')
    my_contributions = Contribution.objects.filter(researcher=user)
    my_equity_histories = EquityHistory.objects.filter(user=user)
    my_payouts = ProfitPayout.objects.filter(user=user).order_by('-created_at')

    if request.method == 'POST':
        form = UserProfileForm(request.POST, instance=user)
        if form.is_valid():
            form.save()
            messages.success(request, "회원 정보가 저장되었습니다.")
            return redirect('profile')
    else:
        form = UserProfileForm(instance=user)

    return render(request, 'profile.html', {
        'form': form,
        'my_labs': my_labs,
        'joined_labs': joined_labs,
        'my_contributions': my_contributions,
        'my_equity_histories': my_equity_histories,
        'my_payouts': my_payouts,
    })


@login_required
def delete_account_view(request):
    if request.method == 'POST':
        user = request.user
        logout(request)
        user.delete()
        messages.success(request, "회원 탈퇴 처리가 완료되었습니다.")
        return redirect('home')

    return render(request, 'delete_account.html')
