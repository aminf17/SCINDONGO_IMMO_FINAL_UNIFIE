from django.urls import path

from .views import (
    UserLoginView, 
    UserLogoutView, 
    RegisterView,
    ResendVerificationEmailView,
    UserListView,
    UserCreateView,
    UserUpdateView,
    UserDeleteView,
    ClientProfileUpdateView,
    ClientChangePasswordView,
    CommercialProfileUpdateView,
    CommercialChangePasswordView,
    registration_pending,
    verify_email,
    PasswordResetRequestView,
    reset_password_done,
    PasswordResetConfirmView
)

urlpatterns = [
    path('login/', UserLoginView.as_view(), name='login'),
    path('logout/', UserLogoutView.as_view(), name='logout'),
    path('register/', RegisterView.as_view(), name='register'),
    path('registration-pending/', registration_pending, name='registration_pending'),
    path('verify-email/<str:token>/', verify_email, name='verify_email'),
    path('resend-verification-email/', ResendVerificationEmailView.as_view(), name='resend_verification_email'),
    
    # Password Reset
    path('forgot-password/', PasswordResetRequestView.as_view(), name='reset_password_request'),
    path('reset-password-done/', reset_password_done, name='reset_password_done'),
    path('reset-password/<str:token>/', PasswordResetConfirmView.as_view(), name='reset_password_confirm'),
    
    # Profile
    path('profil/modifier/', ClientProfileUpdateView.as_view(), name='edit_profile'),
    path('profil/changer-mot-de-passe/', ClientChangePasswordView.as_view(), name='change_password'),
    
    # Routes pour le commercial (profil local)
    path('commercial/profil/modifier/', CommercialProfileUpdateView.as_view(), name='commercial_edit_profile'),
    path('commercial/profil/changer-mot-de-passe/', CommercialChangePasswordView.as_view(), name='commercial_change_password'),
    
    # User Management (Admin)
    path('utilisateurs/', UserListView.as_view(), name='user_list'),
    path('utilisateurs/nouveau/', UserCreateView.as_view(), name='user_create'),
    path('utilisateurs/<uuid:pk>/modifier/', UserUpdateView.as_view(), name='user_edit'),
    path('utilisateurs/<uuid:pk>/supprimer/', UserDeleteView.as_view(), name='user_delete'),
]
