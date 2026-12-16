from django import forms
from django.core.exceptions import ValidationError

from pessoas.models import Contato, Evento, Pessoa
from pessoas.validators import LOGIN_TAMANHO_MAXIMO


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
        cleaned_data = super().clean()

        inicio = cleaned_data.get('dt_inicio')
        fim = cleaned_data.get('dt_fim')

        if inicio and fim and fim < inicio:
            self.add_error(
                'dt_fim',
                'A data de término não pode ser anterior à data de início.',
            )

        return cleaned_data


class CadastroForm(forms.ModelForm):
    email = forms.EmailField(
        widget=forms.EmailInput(
            attrs={
                'class': 'form-control',
                'placeholder': 'exemplo@insa.gov.br',
            }
        )
    )
    telefone = forms.CharField(
        max_length=11,
        widget=forms.TextInput(
            attrs={'class': 'form-control', 'placeholder': '(00) 00000-0000'}
        ),
    )
    senha = forms.CharField(
        label='Senha',
        widget=forms.PasswordInput(
            attrs={
                'class': 'form-control',
                'placeholder': 'Digite sua senha',
            }
        ),
        min_length=8,
    )
    confirmar_senha = forms.CharField(
        label='Confirmar senha',
        widget=forms.PasswordInput(
            attrs={
                'class': 'form-control',
                'placeholder': 'Digite sua senha',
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

    def clean(self):
        dados = super().clean()
        senha_ = dados.get('senha')
        confirmar_senha_ = dados.get('confirmar_senha')

        if senha_ and confirmar_senha_ and senha_ != confirmar_senha_:
            self.add_error(
                'confirmar_senha',
                'As senhas digitadas não coincidem',
            )
        return dados

    @staticmethod
    def _verifica_digitos_telefone(telefone):
        """
        Usa um set por possuir complexidade O(1)
        """
        if (
            not telefone.isacii()
            or not telefone.isdigit()
            or len(telefone) not in set(10, 11)
        ):
            raise ValidationError('O número não é válido.')

    @staticmethod
    def _verifica_existencia_telefone(telefone):
        if Contato.objects.filter(telefone=telefone).exists():
            raise ValidationError('Número de Telefone já cadastrado.')

    def clean_telefone(self):
        telefone_digitado = self.cleaned_data.get('telefone').replace(' ', '')
        self._verifica_digitos_telefone(telefone_digitado)
        self._verifica_existencia_telefone(telefone_digitado)
        return telefone_digitado

    @staticmethod
    def _verifica_padrao_email(email):
        if not email.endswith('@insa.gov.br'):
            raise ValidationError('Este domínio não é permitido.')

    @staticmethod
    def _verifica_existencia_email(email):
        if Contato.objects.filter(email__iexact=email).exists():
            # Não faz diferença de minusculas e maiusculas
            raise ValidationError('E-mail já cadastrado.')

    def clean_email(self):
        email_digitado = self.cleaned_data.get('email').strip().lower()
        self._verifica_padrao_email(email_digitado)
        self._verifica_existencia_email(email_digitado)

        return email_digitado
