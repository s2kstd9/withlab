def role_context(request):
    return {
        'current_user': request.user if hasattr(request, 'user') and request.user.is_authenticated else None,
    }
