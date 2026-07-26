from django import forms
from .models import Lab, OemRequest, Contribution, Product, LabMember

class LabForm(forms.ModelForm):
    class Meta:
        model = Lab
        fields = ['title', 'description', 'recipe_info', 'target_effect', 'image_url']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '예: 센텔라 아시아티카 진정 앰플 연구소'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': '화장품 개발 스토리와 해결하고자 하는 유저의 피부 고민을 적어주세요.'}),
            'recipe_info': forms.Textarea(attrs={'class': 'form-control', 'rows': 5, 'placeholder': '핵심 원료 조합비, 기대효과, 제작 프로세스를 자세히 작성해주세요.'}),
            'target_effect': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '예: 피부 장벽 개선, 주름 개선 및 수분 보습'}),
            'image_url': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '대표 이미지 URL (선택)'}),
        }

class OemRequestForm(forms.ModelForm):
    class Meta:
        model = OemRequest
        fields = ['batch_quantity', 'request_notes']
        widgets = {
            'batch_quantity': forms.NumberInput(attrs={'class': 'form-control', 'min': 10, 'step': 10}),
            'request_notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': '소량/시제품 생산 희망 수량, 용기 사양, 특이 요구사항을 기재하세요.'}),
        }

class OemQuoteForm(forms.ModelForm):
    class Meta:
        model = OemRequest
        fields = ['estimated_material_cost', 'estimated_production_cost', 'estimated_delivery', 'admin_notes']
        widgets = {
            'estimated_material_cost': forms.NumberInput(attrs={'class': 'form-control'}),
            'estimated_production_cost': forms.NumberInput(attrs={'class': 'form-control'}),
            'estimated_delivery': forms.TextInput(attrs={'class': 'form-control'}),
            'admin_notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }

class ContributionForm(forms.ModelForm):
    class Meta:
        model = Contribution
        fields = ['type', 'title', 'content']
        widgets = {
            'type': forms.Select(attrs={'class': 'form-control'}),
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '연구실적 기여 제목'}),
            'content': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': '제안한 아이디어, 실험 포뮬레이션, 홍보 실적의 상세 내용과 증빙을 적어주세요.'}),
        }

class EquityApprovalForm(forms.Form):
    equity_share = forms.DecimalField(
        max_digits=5, decimal_places=2, min_value=0.01, max_value=100.0,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'placeholder': '부여할 지분율 (%)'})
    )
    reason = forms.CharField(
        max_length=255, required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '승인 사유 및 기여도 평가 요약'})
    )

class SignUpForm(forms.Form):
    ROLE_CHOICES = (
        ('MEMBER', '🛍️ 일반 회원 (완성품/DIY원료 구매 & 커뮤니티 참여)'),
        ('RESEARCHER', '🔬 연구원 (연구방 참여 및 공동 아이디어/실험 제안)'),
        ('LEADER', '🧪 연구팀장 (신규 Virtual Lab 개설 & R&D 총괄)'),
    )
    username = forms.CharField(max_length=150, widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '사용할 아이디'}))
    email = forms.EmailField(widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': '이메일 주소'}))
    password = forms.CharField(widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': '비밀번호'}))
    password_confirm = forms.CharField(widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': '비밀번호 확인'}))
    role = forms.ChoiceField(choices=ROLE_CHOICES, widget=forms.Select(attrs={'class': 'form-control'}))
    bio = forms.CharField(required=False, widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': '자기소개 및 관심 뷰티 분야 (선택)'}))
    bank_account = forms.CharField(required=False, widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '수익 정산용 계좌번호 (예: 국민은행 123456-04-987654)'}))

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
        from .models import User
        model = User
        fields = ['email', 'bio', 'bank_account']
        widgets = {
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'bio': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'bank_account': forms.TextInput(attrs={'class': 'form-control'}),
        }

