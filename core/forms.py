from django import forms
from .models import Lab, OemRequest, Contribution, Product, LabMember, User

class LabForm(forms.ModelForm):
    class Meta:
        model = Lab
        fields = ['title', 'target_effect', 'is_public', 'description', 'recipe_info', 'image', 'image_url']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '예: 센텔라 고농축 진정 앰플 연구실'}),
            'target_effect': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '예: 피부 장벽 개선 및 진정 케어'}),
            'is_public': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': '화장품 개발 스토리 및 문제 해결 과제를 적어주세요.'}),
            'recipe_info': forms.Textarea(attrs={'class': 'form-control', 'rows': 5, 'placeholder': '원료 배합 비율, 기대 효과, 레시피 상세 정보를 작성하세요.'}),
            'image': forms.FileInput(attrs={'class': 'form-control', 'id': 'lab_image_file', 'onchange': 'previewImage(this, "lab_preview_img")'}),
            'image_url': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '외부 이미지 URL (선택)'}),
        }

class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ['category', 'lab', 'product_type', 'name', 'subtitle', 'price', 'cost_price', 'oem_cost_per_unit', 'platform_fee_rate', 'stock', 'image', 'image_url', 'recipe_details', 'expected_effect']
        widgets = {
            'category': forms.Select(attrs={'class': 'form-control'}),
            'lab': forms.Select(attrs={'class': 'form-control'}),
            'product_type': forms.Select(attrs={'class': 'form-control'}),
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '상품명'}),
            'subtitle': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '서브 타이틀'}),
            'price': forms.NumberInput(attrs={'class': 'form-control'}),
            'cost_price': forms.NumberInput(attrs={'class': 'form-control'}),
            'oem_cost_per_unit': forms.NumberInput(attrs={'class': 'form-control'}),
            'platform_fee_rate': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.1'}),
            'stock': forms.NumberInput(attrs={'class': 'form-control'}),
            'image': forms.FileInput(attrs={'class': 'form-control', 'id': 'prod_image_file', 'onchange': 'previewImage(this, "prod_preview_img")'}),
            'image_url': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '외부 이미지 URL (선택)'}),
            'recipe_details': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'expected_effect': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }

class OemRequestForm(forms.ModelForm):
    class Meta:
        model = OemRequest
        fields = ['batch_quantity', 'request_notes']
        widgets = {
            'batch_quantity': forms.NumberInput(attrs={'class': 'form-control', 'min': 10, 'step': 10}),
            'request_notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': '의뢰 용량, 사양, 용기 종류 및 대학 연구실 전달 요청사항'}),
        }

class ContributionForm(forms.ModelForm):
    class Meta:
        model = Contribution
        fields = ['type', 'title', 'content']
        widgets = {
            'type': forms.Select(attrs={'class': 'form-control'}),
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '실적 기여 제목'}),
            'content': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': '제안한 아이디어, 포뮬레이션 실험, 시장조사, 홍보 활동의 상세 내용과 증빙을 입력하세요.'}),
        }

class EquityApprovalForm(forms.Form):
    equity_share = forms.DecimalField(
        max_digits=5, decimal_places=2, min_value=0.01, max_value=100.0,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'placeholder': '부여 지분율 (%)'})
    )
    reason = forms.CharField(
        max_length=255, required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '승인 사유 및 기여도 평가 요약'})
    )

class SignUpForm(forms.Form):
    ROLE_CHOICES = (
        ('MEMBER', '🛍️ 일반 회원 (완성품/DIY원료 구매 & 커뮤니티 참여)'),
        ('RESEARCHER', '🔬 연구원 (연구방 참여 및 아이디어/실험/시장조사 제안)'),
        ('LEADER', '🧪 연구팀장 (신규 Virtual Lab 개설 & R&D 총괄)'),
    )
    username = forms.CharField(max_length=150, widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '아이디'}))
    email = forms.EmailField(widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': '이메일 주소'}))
    password = forms.CharField(widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': '비밀번호'}))
    password_confirm = forms.CharField(widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': '비밀번호 확인'}))
    role = forms.ChoiceField(choices=ROLE_CHOICES, widget=forms.Select(attrs={'class': 'form-control'}))
    bio = forms.CharField(required=False, widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': '자기소개 및 관심 분야 (선택)'}))
    bank_account = forms.CharField(required=False, widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '수익 정산용 계좌번호'}))

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get('password')
        password_confirm = cleaned_data.get('password_confirm')
        if password and password_confirm and password != password_confirm:
            raise forms.ValidationError("비밀번호와 비밀번호 확인이 일치하지 않습니다.")
        return cleaned_data

class LoginForm(forms.Form):
    username = forms.CharField(widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '아이디'}))
    password = forms.CharField(widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': '비밀번호'}))

class UserProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ['email', 'bio', 'bank_account']
        widgets = {
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'bio': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'bank_account': forms.TextInput(attrs={'class': 'form-control'}),
        }
