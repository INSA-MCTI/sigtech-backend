from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from pessoas.models import Contato, Evento, Pessoa
from pessoas.validators import (
    DOMINIO_EMAIL_INSTITUCIONAL,
    LOGIN_TAMANHO_MAXIMO,
    NOME_MINIMO_PARTES,
    validar_telefone,
)


# Estilo do formulário de login com Bootstrap 5
class LoginForm(forms.Form):
    """
    Formulário de autenticação de usuário
    """

    login = forms.CharField(
        label='Login',
        max_length=LOGIN_TAMANHO_MAXIMO,
        widget=forms.TextInput(
            attrs={
                'class': 'form-control',
                'autocomplete': 'username',
            }
        ),
    )
    senha = forms.CharField(
        label='Senha',
        strip=True,
        widget=forms.PasswordInput(
            attrs={
                'class': 'form-control',
                'autocomplete': 'current-password',
            }
        ),
    )


class EventoForm(forms.ModelForm):
    dt_inicio = forms.DateTimeField(
        label='Data/Hora Início',
        input_formats=['%Y-%m-%dT%H:%M'],
        widget=forms.DateTimeInput(
            format='%Y-%m-%dT%H:%M',
            attrs={
                'type': 'datetime-local',
                'class': 'form-control',
            },
        ),
    )

    dt_fim = forms.DateTimeField(
        label='Data/Hora Fim',
        input_formats=['%Y-%m-%dT%H:%M'],
        widget=forms.DateTimeInput(
            format='%Y-%m-%dT%H:%M',
            attrs={
                'type': 'datetime-local',
                'class': 'form-control',
            },
        ),
    )

    class Meta:
        model = Evento

        fields = [
            'titulo',
            'tipo',
            'dt_inicio',
            'dt_fim',
            'geral',
            'descricao',
        ]

        widgets = {
            'titulo': forms.TextInput(attrs={'class': 'form-control'}),
            'tipo': forms.Select(attrs={'class': 'form-select'}),
            'geral': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'descricao': forms.Textarea(
                attrs={
                    'class': 'form-control',
                    'rows': 4,
                }
            ),
        }

    def clean(self):
        dados = super().clean()

        inicio = dados.get('dt_inicio')
        fim = dados.get('dt_fim')

        if inicio and fim and fim < inicio:
            self.add_error(
                'dt_fim',
                ValidationError(
                    'A data de término não pode ser anterior à'
                    ' data de início.',
                    code='evento_data_fim_anterior',
                ),
            )

        return dados


class CadastroForm(forms.ModelForm):
    email = forms.EmailField(
        label='E-mail',
        max_length=254,
        widget=forms.EmailInput(
            attrs={
                'class': 'form-control',
                'placeholder': f'exemplo{DOMINIO_EMAIL_INSTITUCIONAL}',
                'autocomplete': 'email',
            }
        ),
    )
    telefone = forms.CharField(
        label='Telefone',
        max_length=11,
        widget=forms.TextInput(
            attrs={
                'class': 'form-control',
                'placeholder': 'Somente números com DDD',
                'inputmode': 'numeric',
                'autocomplete': 'tel',
            }
        ),
    )
    senha = forms.CharField(
        label='Senha',
        strip=True,
        widget=forms.PasswordInput(
            attrs={
                'class': 'form-control',
                'placeholder': 'Digite sua senha',
                'autocomplete': 'new-password',
            }
        ),
        min_length=8,
    )
    confirmar_senha = forms.CharField(
        label='Confirmar senha',
        strip=True,
        widget=forms.PasswordInput(
            attrs={
                'class': 'form-control',
                'placeholder': 'Digite sua senha',
                'autocomplete': 'new-password',
            }
        ),
        min_length=8,
    )

    class Meta:
        model = Pessoa
        fields = ('nome', 'cpf', 'data_nascimento', 'sexo')

        # Define a aparência dos campos
        widgets = {
            'nome': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'placeholder': 'Digite o nome completo',
                }
            ),
            'cpf': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'placeholder': 'Somente números',
                    'maxlength': '11',
                }
            ),
            'data_nascimento': forms.DateInput(
                attrs={'class': 'form-control', 'type': 'date'}
            ),
            'sexo': forms.Select(attrs={'class': 'form-select'}),
        }

    def clean_nome(self):
        partes = self.cleaned_data['nome'].split()

        if len(partes) < NOME_MINIMO_PARTES:
            raise ValidationError(
                'Informe o nome e pelo menos um sobrenome',
                code='nome_incompleto',
            )
        return ' '.join(partes)

    def clean(self):
        dados = super().clean()
        senha = dados.get('senha')
        confirmar_senha_ = dados.get('confirmar_senha')

        if senha and confirmar_senha_ and senha != confirmar_senha_:
            self.add_error(
                'confirmar_senha',
                ValidationError(
                    'As senhas digitadas não coincidem',
                    code='senhas_diferentes',
                ),
            )

        if senha:
            conta = get_user_model()(
                first_name=dados.get('nome', ''),
                email=dados.get('email', ''),
            )

            try:
                validate_password(senha, user=conta)
            except ValidationError as erro:
                self.add_error('senha', erro)

        return dados

    @staticmethod
    def _verifica_existencia_telefone(telefone):
        if Contato.objects.filter(telefone=telefone).exists():
            raise ValidationError(
                'Número de Telefone já cadastrado.', code='telefone_duplicado'
            )

    def clean_telefone(self):
        telefone = self.cleaned_data['telefone']
        validar_telefone(telefone)
        self._verifica_existencia_telefone(telefone)
        return telefone

    @staticmethod
    def _verifica_padrao_email(email):
        if not email.endswith(DOMINIO_EMAIL_INSTITUCIONAL):
            raise ValidationError(
                'Este domínio não é permitido.',
                code='email_dominio_invalido',
            )

    @staticmethod
    def _verifica_existencia_email(email):
        if Contato.objects.filter(email__iexact=email).exists():
            # Não faz diferença de minusculas e maiusculas
            raise ValidationError(
                'E-mail já cadastrado.', code='email_duplicado'
            )

    def clean_email(self):
        email = self.cleaned_data['email'].lower()
        self._verifica_padrao_email(email)
        self._verifica_existencia_email(email)

        return email
