from .models import User

def role_context(request):
    """
    모든 템플릿에서 상단 빠른 역할 전환(Quick Role Switcher) 및 롤 정보를 쉽게 참조할 수 있도록 전역 context 제공
    """
    demo_users = {
        'admin': User.objects.filter(role='ADMIN').first(),
        'leader': User.objects.filter(role='LEADER').first(),
        'researcher': User.objects.filter(role='RESEARCHER').first(),
        'member': User.objects.filter(role='MEMBER').first(),
    }
    return {
        'demo_users': demo_users,
        'current_user': request.user if request.user.is_authenticated else None,
    }
