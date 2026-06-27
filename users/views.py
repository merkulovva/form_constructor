from django.shortcuts import render, redirect
from django.contrib.auth import (
    login,
    authenticate,
    logout,
    update_session_auth_hash
)
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.views.generic import TemplateView
from .forms import (
    CustomUserCreationForm,
    CustomAuthenticationForm,
    ProfileSettingsForm,
    CustomPasswordChangeForm
)


class LoginView(TemplateView):
    template_name = 'users/login.html'

    def get(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect('home')
        form = CustomAuthenticationForm()
        return render(request, self.template_name, {'form': form})

    def post(self, request, *args, **kwargs):
        form = CustomAuthenticationForm(request, data=request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(username=username, password=password)
            if user is not None:
                login(request, user)
                messages.success(
                    request, f'Добро пожаловать, {user.username}!')
                return redirect('home')
        return render(request, self.template_name, {'form': form})


class RegisterView(TemplateView):
    template_name = 'users/register.html'

    def get(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect('home')
        form = CustomUserCreationForm()
        return render(request, self.template_name, {'form': form})

    def post(self, request, *args, **kwargs):
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, 'Регистрация прошла успешно!')
            return redirect('home')
        return render(request, self.template_name, {'form': form})


def home(request):
    return render(request, 'home.html')


def logout_view(request):
    logout(request)
    messages.success(request, 'Вы успешно вышли из системы')
    return redirect('home')


@login_required
def profile_settings(request):
    if request.method == 'POST':
        form = ProfileSettingsForm(request.POST, instance=request.user)
        if form.is_valid():
            user = form.save(commit=False)
            if 'theme' in form.cleaned_data:
                user.theme = form.cleaned_data['theme']
            user.save()
            messages.success(request, 'Ваши данные успешно обновлены!')
            return redirect('profile')
        else:
            messages.error(request, 'Пожалуйста, исправьте ошибки в форме')
    else:
        form = ProfileSettingsForm(instance=request.user)

    return render(request, 'users/profile_settings.html', {
        'form': form,
        'user': request.user,
    })


@login_required
def password_change(request):
    if request.method == 'POST':
        form = CustomPasswordChangeForm(user=request.user, data=request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            messages.success(request, 'Пароль успешно изменён!')
            return redirect('profile')
        else:
            messages.error(request, 'Пожалуйста, исправьте ошибки в форме')
    else:
        form = CustomPasswordChangeForm(user=request.user)

    return render(request, 'users/password_change.html', {'form': form})


@login_required
def delete_account(request):
    if request.method == 'POST':
        user = request.user

        confirm = request.POST.get('confirm_delete')
        if confirm == 'yes':
            username = user.username

            user.delete()

            logout(request)

            messages.success(
                request, f'Аккаунт "{username}" успешно удален. Мы будем рады видеть вас снова!')
            return redirect('home')
        else:
            messages.error(
                request, 'Пожалуйста, подтвердите удаление аккаунта')
            return redirect('profile')

    return render(request, 'users/confirm_delete_account.html', {
        'user': request.user
    })
