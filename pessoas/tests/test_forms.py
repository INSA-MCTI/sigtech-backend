from datetime import date, datetime, timedelta

import pytest
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from pessoas.forms import CadastroForm, EventoForm, LoginForm
from pessoas.models import Contato, Evento, Pessoa, SexoEnum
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


class CadastroFormDadosPessoaisTest(CadastroFormBase):
    def test_nome_valido(self):
        formulario = CadastroForm(data=self.dados)
        assert formulario.is_valid(), formulario.errors
        assert formulario.cleaned_data['nome'] == 'Carlos Souza'

    def test_nome_obrigatorio(self):
        self.dados['nome'] = ''
        formulario = CadastroForm(data=self.dados)
        assert not formulario.is_valid()
        assert formulario.has_error('nome', 'required')

    def test_nome_incompleto(self):
        self.dados['nome'] = 'Carlos'
        formulario = CadastroForm(data=self.dados)
        assert not formulario.is_valid()
        assert formulario.has_error('nome', 'nome_incompleto')

    def test_nome_normalizado(self):
        self.dados['nomes'] = ' Carlos  Souza  '
        formulario = CadastroForm(data=self.dados)
        assert formulario.is_valid(), formulario.errors
        assert formulario.cleaned_data['nome'] == 'Carlos Souza'

    def test_nome_tamanho_excedido(self):
        self.dados['nome'] = 'a' * 250 + ' Souza'
        formulario = CadastroForm(data=self.dados)
        assert not formulario.is_valid()
        assert formulario.has_error('nome', 'max_length')

    def test_cpf_valido(self):
        formulario = CadastroForm(data=self.dados)
        assert formulario.is_valid(), formulario.errors
        assert formulario.cleaned_data['cpf'] == '12345678909'

    def test_cpf_invalido(self):
        self.dados['cpf'] = '12345678911'
        formulario = CadastroForm(data=self.dados)
        assert not formulario.is_valid()
        assert formulario.has_error('cpf')

    def test_cpf_obrigatorio(self):
        self.dados['cpf'] = ''
        formulario = CadastroForm(data=self.dados)
        assert not formulario.is_valid()
        assert formulario.has_error('cpf', 'required')

    def test_cpf_duplicado(self):
        Pessoa.objects.create(
            nome='Maria Silva',
            cpf=self.dados['cpf'],
            data_nascimento=date(1995, 5, 10),
            sexo='F',
        )

        formulario = CadastroForm(data=self.dados)
        assert not formulario.is_valid()
        assert formulario.has_error('cpf', 'unique')

    def test_data_nascimento_valida(self):
        formulario = CadastroForm(data=self.dados)
        assert formulario.is_valid(), formulario.errors
        assert formulario.cleaned_data['data_nascimento'] == date(1990, 5, 10)

    def test_data_nascimento_futura(self):
        data_futura = date.today() + timedelta(days=1)
        self.dados['data_nascimento'] = data_futura.isoformat()

        formulario = CadastroForm(data=self.dados)
        assert not formulario.is_valid()
        assert formulario.has_error('data_nascimento')

    def test_data_nascimento_obrigatoria(self):
        self.dados['data_nascimento'] = ''
        formulario = CadastroForm(data=self.dados)
        assert not formulario.is_valid()
        assert formulario.has_error('data_nascimento', 'required')

    def test_data_nasciment_formato_invalido(self):
        self.dados['data_nascimento'] = 'data-invalida'
        formulario = CadastroForm(data=self.dados)
        assert not formulario.is_valid()
        assert formulario.has_error('data_nascimento', 'invalid')

    def test_sexo_valido(self):
        for sexo in SexoEnum.values:
            with self.subTest(sexo=sexo):
                self.dados['sexo'] = sexo

                formulario = CadastroForm(data=self.dados)
                assert formulario.is_valid(), formulario.errors
                assert formulario.cleaned_data['sexo'] == sexo

    def test_sexo_invalido(self):
        self.dados['sexo'] = '?'
        formulario = CadastroForm(data=self.dados)
        assert not formulario.is_valid()
        assert formulario.has_error('sexo', 'invalid_choice')

    def test_sexo_obrigatorio(self):
        self.dados['sexo'] = ''
        formulario = CadastroForm(data=self.dados)
        assert not formulario.is_valid()
        assert formulario.has_error('sexo', 'required')


class CadastroFormIntegracaoTest(CadastroFormBase):
    def test_salvar_pessoa(self):
        self.dados['nome'] = '  Carlos   Souza  '
        formulario = CadastroForm(data=self.dados)
        assert formulario.is_valid(), formulario.errors

        pessoa = formulario.save()
        pessoa.refresh_from_db()

        assert pessoa.nome == 'Carlos Souza'
        assert pessoa.cpf == '12345678909'
        assert pessoa.data_nascimento == date(1990, 5, 10)
        assert pessoa.sexo == 'M'

    def test_salvar_sem_commit(self):
        formulario = CadastroForm(data=self.dados)
        assert formulario.is_valid(), formulario.errors
        pessoa = formulario.save(commit=False)
        assert pessoa.pk is None
        assert not Pessoa.objects.filter(cpf=self.dados['cpf']).exists()

    def test_formulario_invalido_nao_salva(self):
        self.dados['email'] = 'carlos.souza@gmail.com'
        formulario = CadastroForm(data=self.dados)
        assert not formulario.is_valid()
        with pytest.raises(ValueError, match="didn't validate"):
            formulario.save()

        assert not Pessoa.objects.filter(cpf=self.dados['cpf']).exists()

    def test_multiplos_campos_invalidos(self):
        self.dados['nome'] = 'Carlos'
        self.dados['cpf'] = '12345678911'
        self.dados['email'] = 'carlos.souza@gmail.com'
        self.dados['telefone'] = '123'

        formulario = CadastroForm(data=self.dados)
        assert not formulario.is_valid()
        assert set(formulario.errors) == {
            'nome',
            'cpf',
            'email',
            'telefone',
        }


class EventoFormBase(TestCase):
    def setUp(self):
        self.dados = {
            'titulo': 'Treinamento institucional',
            'tipo': Evento.TipoEvento.TREINAMENTO,
            'dt_inicio': '2027-01-10T08:00',
            'dt_fim': '2027-01-10T12:00',
            'geral': False,
            'descricao': 'Treinamento dos colaboradores.',
        }


class EventoFormCamposTest(EventoFormBase):
    def test_titulo_valido(self):
        formulario = EventoForm(data=self.dados)

        assert formulario.is_valid(), formulario.errors
        assert formulario.cleaned_data['titulo'] == 'Treinamento institucional'

    def test_titulo_obrigatorio(self):
        self.dados['titulo'] = ''

        formulario = EventoForm(data=self.dados)

        assert not formulario.is_valid()
        assert formulario.has_error('titulo', 'required')

    def test_titulo_tamanho_excedido(self):
        self.dados['titulo'] = 'a' * 101

        formulario = EventoForm(data=self.dados)

        assert not formulario.is_valid()
        assert formulario.has_error('titulo', 'max_length')

    def test_tipo_valido(self):
        for tipo in Evento.TipoEvento.values:
            with self.subTest(tipo=tipo):
                self.dados['tipo'] = tipo

                formulario = EventoForm(data=self.dados)

                assert formulario.is_valid(), formulario.errors
                assert formulario.cleaned_data['tipo'] == tipo

    def test_tipo_invalido(self):
        self.dados['tipo'] = '?'

        formulario = EventoForm(data=self.dados)

        assert not formulario.is_valid()
        assert formulario.has_error('tipo', 'invalid_choice')

    def test_tipo_obrigatorio(self):
        self.dados['tipo'] = ''

        formulario = EventoForm(data=self.dados)

        assert not formulario.is_valid()
        assert formulario.has_error('tipo', 'required')

    def test_evento_geral(self):
        self.dados['geral'] = 'on'
        formulario = EventoForm(data=self.dados)
        assert formulario.is_valid(), formulario.errors
        assert formulario.cleaned_data['geral'] is True

    def test_evento_individual(self):
        self.dados.pop('geral')
        formulario = EventoForm(data=self.dados)
        assert formulario.is_valid(), formulario.errors
        assert formulario.cleaned_data['geral'] is False

    def test_evento_descricao_preenchida(self):
        formulario = EventoForm(data=self.dados)
        assert formulario.is_valid(), formulario.errors
        assert (
            formulario.cleaned_data['descricao']
            == 'Treinamento dos colaboradores.'
        )

    def test_evento_sem_descricao(self):
        self.dados['descricao'] = ''
        formulario = EventoForm(data=self.dados)
        assert formulario.is_valid(), formulario.errors
        assert not formulario.cleaned_data['descricao']


class EventoFormDatasTest(EventoFormBase):
    def test_datas_validas(self):
        formulario = EventoForm(data=self.dados)

        assert formulario.is_valid(), formulario.errors

        inicio = formulario.cleaned_data['dt_inicio']
        fim = formulario.cleaned_data['dt_fim']

        assert inicio == timezone.make_aware(datetime(2027, 1, 10, 8, 0))

        assert fim == timezone.make_aware(datetime(2027, 1, 10, 12, 0))

        assert fim > inicio

    def test_datas_iguais(self):
        self.dados['dt_fim'] = self.dados['dt_inicio']
        formulario = EventoForm(data=self.dados)

        assert formulario.is_valid(), formulario.errors
        assert (
            formulario.cleaned_data['dt_fim']
            == formulario.cleaned_data['dt_inicio']
        )

    def test_data_final_anterior(self):
        self.dados['dt_fim'] = '2027-01-10T07:00'

        formulario = EventoForm(data=self.dados)
        assert not formulario.is_valid()
        assert formulario.has_error('dt_fim', 'evento_data_fim_anterior')

    def test_data_inicial_obrigatoria(self):
        self.dados['dt_inicio'] = ''
        formulario = EventoForm(data=self.dados)
        assert not formulario.is_valid()
        assert formulario.has_error('dt_inicio', 'required')

    def test_data_final_obrigatoria(self):
        self.dados['dt_fim'] = ''
        formulario = EventoForm(data=self.dados)
        assert not formulario.is_valid()
        assert formulario.has_error('dt_fim', 'required')

    def test_data_inicial_invalida(self):
        self.dados['dt_inicio'] = 'data-invalida'
        formulario = EventoForm(data=self.dados)
        assert not formulario.is_valid()
        assert formulario.has_error('dt_inicio', 'invalid')

    def test_data_final_invalida(self):
        self.dados['dt_fim'] = '2027-02-30T12:00'
        formulario = EventoForm(data=self.dados)
        assert not formulario.is_valid()
        assert formulario.has_error('dt_fim', 'invalid')


class EventoFormIntegracaoTest(EventoFormBase):
    @classmethod
    def setUpTestData(cls):
        cls.criador = get_user_model().objects.create_user(
            username='criador_teste',
        )

    def test_criar_evento(self):
        formulario = EventoForm(data=self.dados)
        assert formulario.is_valid(), formulario.errors
        evento = formulario.save(commit=False)
        assert evento.pk is None

        evento.criador = self.criador
        evento.save()
        evento.refresh_from_db()

        assert evento.pk is not None
        assert evento.criador == self.criador
        assert evento.titulo == self.dados['titulo']
        assert evento.tipo == self.dados['tipo']
        assert evento.dt_inicio == formulario.cleaned_data['dt_inicio']
        assert evento.dt_fim == formulario.cleaned_data['dt_fim']
        assert evento.geral is False
        assert evento.descricao == self.dados['descricao']

    def test_editar_evento(self):
        formulario = EventoForm(data=self.dados)
        assert formulario.is_valid(), formulario.errors

        evento = formulario.save(commit=False)
        evento.criador = self.criador
        evento.save()

        pk_original = evento.pk

        self.dados['titulo'] = 'Treinamento atualizado'
        self.dados['dt_fim'] = '2027-01-10T14:00'
        self.dados['geral'] = 'on'

        formulario = EventoForm(
            data=self.dados,
            instance=evento,
        )

        assert formulario.is_valid(), formulario.errors

        evento_atualizado = formulario.save()
        evento_atualizado.refresh_from_db()

        assert evento_atualizado.pk == pk_original
        assert evento_atualizado.titulo == 'Treinamento atualizado'
        assert evento_atualizado.criador == self.criador
        assert evento_atualizado.geral is True
        assert evento_atualizado.dt_fim == formulario.cleaned_data['dt_fim']
        assert Evento.objects.count() == 1

    def test_evento_invalido_nao_salva(self):
        self.dados['dt_fim'] = '2027-01-10T07:00'
        formulario = EventoForm(data=self.dados)

        assert not formulario.is_valid()
        assert formulario.has_error('dt_fim', 'evento_data_fim_anterior')

        with pytest.raises(
            ValueError,
            match='he Evento could not '
            "be created because the data didn't validate.",
        ):
            formulario.save()

        assert not Evento.objects.exists()
