from datetime import date

from django.test import SimpleTestCase, TestCase

from pessoas.forms import CadastroForm, LoginForm
from pessoas.models import Contato, Pessoa
from pessoas.validators import LOGIN_TAMANHO_MAXIMO


class LoginFormTest(SimpleTestCase):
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


class CadastroFormBase(TestCase):
    def setUp(self):
        self.dados = {
            'nome': 'Carlos Souza',
            'cpf': '12345678909',
            'data_nascimento': '1990-05-10',
            'sexo': 'M',
            'email': 'carlos.souza@insa.gov.br',
            'telefone': '83999999999',
            'senha': 'SenhaTeste123!',
            'confirmar_senha': 'SenhaTeste123!',
        }


class CadastroFormTelefoneTest(CadastroFormBase):
    def test_telefone_celular_valido(self):
        formulario = CadastroForm(data=self.dados)
        assert formulario.is_valid(), formulario.errors
        assert formulario.cleaned_data['telefone'] == '83999999999'

    def test_telefone_fixo_valido(self):
        self.dados['telefone'] = '8333334444'
        formulario = CadastroForm(data=self.dados)
        assert formulario.is_valid(), formulario.errors
        assert formulario.cleaned_data['telefone'] == '8333334444'

    def test_telefone_tamanho_insuficiente(self):
        self.dados['telefone'] = '839999999'
        formulario = CadastroForm(data=self.dados)
        assert not formulario.is_valid()
        assert (
            formulario.errors.as_data()['telefone'][0].code
            == 'telefone_tamanho_invalido'
        )

    def test_telefone_tamanho_excedido(self):
        self.dados['telefone'] = '839999999999'
        formulario = CadastroForm(data=self.dados)
        assert not formulario.is_valid()
        assert formulario.errors.as_data()['telefone'][0].code == 'max_length'

    def test_telefone_com_letras(self):
        self.dados['telefone'] = '8399999abcd'
        formulario = CadastroForm(data=self.dados)
        assert not formulario.is_valid()
        assert (
            formulario.errors.as_data()['telefone'][0].code
            == 'telefone_digitos_invalidos'
        )

    def test_telefone_com_caracteres_especiais(self):
        self.dados['telefone'] = '8399999-999'
        formulario = CadastroForm(data=self.dados)
        assert not formulario.is_valid()
        assert (
            formulario.errors.as_data()['telefone'][0].code
            == 'telefone_digitos_invalidos'
        )

    def test_telefone_contendo_espacos_internos(self):
        self.dados['telefone'] = '83 99999999'
        formulario = CadastroForm(data=self.dados)
        assert not formulario.is_valid()
        assert (
            formulario.errors.as_data()['telefone'][0].code
            == 'telefone_digitos_invalidos'
        )

    def test_telefone_obrigatorio(self):
        self.dados['telefone'] = ''
        formulario = CadastroForm(data=self.dados)
        assert not formulario.is_valid()
        assert formulario.errors.as_data()['telefone'][0].code == 'required'

    def test_telefone_duplicado(self):
        pessoa = Pessoa.objects.create(
            nome='Maria Silva',
            cpf='52998224725',
            data_nascimento=date(1995, 5, 10),
        )

        Contato.objects.create(
            pessoa=pessoa,
            telefone=self.dados['telefone'],
            email='maria.silva@insa.gov.br',
        )

        formulario = CadastroForm(data=self.dados)
        assert not formulario.is_valid()
        assert (
            formulario.errors.as_data()['telefone'][0].code
            == 'telefone_duplicado'
        )


class CadastroFormEmailTest(CadastroFormBase):
    def test_email_institucional_valido(self):
        formulario = CadastroForm(data=self.dados)
        assert formulario.is_valid(), formulario.errors
        assert formulario.cleaned_data['email'] == 'carlos.souza@insa.gov.br'

    def test_email_obrigatorio(self):
        self.dados['email'] = ''
        formulario = CadastroForm(data=self.dados)

        assert not formulario.is_valid()
        assert formulario.errors.as_data()['email'][0].code == 'required'

    def test_email_formato_invalido(self):
        self.dados['email'] = 'carlos.souza'
        formulario = CadastroForm(data=self.dados)

        assert not formulario.is_valid()
        assert formulario.errors.as_data()['email'][0].code == 'invalid'

    def test_email_dominio_externo(self):
        self.dados['email'] = 'carlos.souza@gmail.com'
        formulario = CadastroForm(data=self.dados)

        assert not formulario.is_valid()
        assert (
            formulario.errors.as_data()['email'][0].code
            == 'email_dominio_invalido'
        )

    def test_email_tamanho_excedido(self):
        self.dados['email'] = 'a' * 243 + '@insa.gov.br'

        formulario = CadastroForm(data=self.dados)
        assert not formulario.is_valid()
        assert formulario.has_error('email', 'max_length')

    def test_email_dominio_semelhante(self):
        self.dados['email'] = 'carlos.souza@falsoinsa.gov.br'
        formulario = CadastroForm(data=self.dados)
        assert not formulario.is_valid()
        assert (
            formulario.errors.as_data()['email'][0].code
            == 'email_dominio_invalido'
        )

    def test_email_dominio_sufixo_adicional(self):
        self.dados['email'] = 'carlos.souza@insa.gov.br.com'

        formulario = CadastroForm(data=self.dados)

        assert not formulario.is_valid()
        assert (
            formulario.errors.as_data()['email'][0].code
            == 'email_dominio_invalido'
        )

    def test_email_subdominio(self):
        self.dados['email'] = 'carlos.souza@ti.insa.gov.br'
        formulario = CadastroForm(data=self.dados)
        assert not formulario.is_valid()
        assert (
            formulario.errors.as_data()['email'][0].code
            == 'email_dominio_invalido'
        )

    def test_email_com_letras_maiusculas(self):
        self.dados['email'] = 'Carlos.Souza@INSA.GOV.BR'
        formulario = CadastroForm(data=self.dados)
        assert formulario.is_valid(), formulario.errors
        assert formulario.cleaned_data['email'] == 'carlos.souza@insa.gov.br'

    def test_email_espacos_extremidades(self):
        self.dados['email'] = ' carlos.souza@insa.gov.br '
        formulario = CadastroForm(data=self.dados)
        assert formulario.is_valid(), formulario.errors
        assert formulario.cleaned_data['email'] == 'carlos.souza@insa.gov.br'

    @staticmethod
    def _criar_contato(email):
        """
        Método auxiliar para criação de contato
        """
        pessoa = Pessoa.objects.create(
            nome='Maria Silva',
            cpf='52998224725',
            data_nascimento=date(1992, 8, 15),
        )

        return Contato.objects.create(
            pessoa=pessoa, telefone='8332220101', email=email
        )

    def test_email_duplicado(self):
        self._criar_contato('carlos.souza@insa.gov.br')
        self.dados['email'] = 'carlos.souza@insa.gov.br'
        formulario = CadastroForm(data=self.dados)
        assert not formulario.is_valid()
        assert formulario.has_error('email', 'email_duplicado')

    def test_email_duplicado_capitalizacao(self):
        self._criar_contato('Carlos.Souza@INSA.GOV.BR')
        self.dados['email'] = 'carlos.souza@insa.gov.br'
        formulario = CadastroForm(data=self.dados)
        assert not formulario.is_valid()
        assert formulario.has_error('email', 'email_duplicado')


class CadastroFormSenhaTest(CadastroFormBase):
    def test_senhas_validas(self):
        formulario = CadastroForm(data=self.dados)
        assert formulario.is_valid(), formulario.errors
        assert (
            formulario.cleaned_data['senha']
            == formulario.cleaned_data['confirmar_senha']
        )

    def test_senha_obrigatoria(self):
        self.dados['senha'] = ''
        formulario = CadastroForm(data=self.dados)
        assert not formulario.is_valid()
        assert formulario.has_error('senha', 'required')

    def test_confirmacao_obrigatoria(self):
        self.dados['confirmar_senha'] = ''
        formulario = CadastroForm(data=self.dados)
        assert not formulario.is_valid()
        assert formulario.has_error('confirmar_senha', 'required')

    def test_senha_tamanho_insuficiente(self):
        self.dados['senha'] = 'Abc123'
        formulario = CadastroForm(data=self.dados)
        assert not formulario.is_valid()
        assert formulario.has_error('senha', 'min_length')

    def test_confirmacao_tamanho_insuficiente(self):
        self.dados['confirmar_senha'] = 'Abc123'
        formulario = CadastroForm(data=self.dados)
        assert not formulario.is_valid()
        assert formulario.has_error('confirmar_senha', 'min_length')

    def test_senhas_diferentes(self):
        self.dados['confirmar_senha'] = 'OutraSenha456!'
        formulario = CadastroForm(data=self.dados)
        assert not formulario.is_valid()
        assert formulario.has_error(
            'confirmar_senha',
            'senhas_diferentes',
        )

    def test_senhas_espacos_extremidades(self):
        self.dados['senha'] = ' SenhaTeste123! '
        formulario = CadastroForm(data=self.dados)
        assert formulario.is_valid(), formulario.errors
        assert formulario.cleaned_data['senha'] == 'SenhaTeste123!'

    def test_confirmacao_espacos_extremidades(self):
        self.dados['confirmar_senha'] = ' SenhaTeste123! '
        formulario = CadastroForm(data=self.dados)
        assert formulario.is_valid(), formulario.errors
        assert formulario.cleaned_data['confirmar_senha'] == 'SenhaTeste123!'

    def test_senha_comum(self):
        self.dados['senha'] = 'password'
        self.dados['confirmar_senha'] = 'password'
        formulario = CadastroForm(data=self.dados)
        assert not formulario.is_valid()
        assert formulario.has_error('senha', 'password_too_common')

    def test_senha_exclusivamente_numerica(self):
        self.dados['senha'] = '862097531'
        self.dados['confirmar_senha'] = '8642097531'
        formulario = CadastroForm(data=self.dados)
        assert not formulario.is_valid()
        assert formulario.has_error(
            'senha',
            'password_entirely_numeric',
        )

    def test_senha_semelhante_dados_pessoais(self):
        self.dados['senha'] = 'Carlos Souza'
        self.dados['confirmar_senha'] = 'Carlos Souza'
        formulario = CadastroForm(data=self.dados)

        assert not formulario.is_valid()
        assert formulario.has_error(
            'senha',
            'password_too_similar',
        )
