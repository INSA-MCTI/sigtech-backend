from django.test import TestCase

from pessoas.forms import LoginForm
from pessoas.validators import LOGIN_TAMANHO_MAXIMO


class LoginFormTest(TestCase):
    def setUp(self):
        self.dados = {
            'login': 'carlos.souza',
            'senha': 'SenhaTeste123!',
        }

    def test_formulario_valido(self):
        formulario = LoginForm(data=self.dados)
        assert formulario.is_valid()

    def test_login_obrigatorio(self):
        self.dados['login'] = ''

        formulario = LoginForm(data=self.dados)
        assert not formulario.is_valid()
        assert formulario.errors.as_data()['login'][0].code == 'required'

    def test_senha_obrigatoria(self):
        self.dados['senha'] = ''

        formulario = LoginForm(data=self.dados)
        assert not formulario.is_valid()
        assert formulario.errors.as_data()['senha'][0].code == 'required'

    def test_remocao_espacos_senha(self):
        self.dados['senha'] = ' SenhaTeste123!'
        formulario = LoginForm(data=self.dados)
        assert formulario.is_valid()
        assert formulario.cleaned_data['senha'] == 'SenhaTeste123!'

    def test_senha_com_espacos_internos(self):
        self.dados['senha'] = 'Senha Teste 123!'

        formulario = LoginForm(data=self.dados)

        assert formulario.is_valid()
        assert formulario.cleaned_data['senha'] == 'Senha Teste 123!'

    def test_senha_apenas_espacos(self):
        self.dados['senha'] = '    '
        formulario = LoginForm(data=self.dados)
        assert not formulario.is_valid()
        assert formulario.errors.as_data()['senha'][0].code == 'required'

    def test_remocao_espacos_login(self):
        self.dados['login'] == '  carlos.souza  '
        formulario = LoginForm(data=self.dados)

        assert formulario.is_valid()
        assert formulario.cleaned_data['login'] == 'carlos.souza'

    def test_login_tamanho_maximo_permitido(self):
        self.dados['login'] = 'a' * LOGIN_TAMANHO_MAXIMO
        formulario = LoginForm(data=self.dados)

        assert formulario.is_valid()

    def test_login_tamanho_excedido(self):
        self.dados['login'] = 'a' * (LOGIN_TAMANHO_MAXIMO + 1)
        formulario = LoginForm(data=self.dados)

        assert not formulario.is_valid()
        assert formulario.errors.as_data()['login'][0].code == 'max_length'
