from datetime import datetime, timedelta
from http import HTTPStatus
from unittest.mock import patch

from django.contrib.auth import SESSION_KEY, get_user_model
from django.contrib.messages import get_messages
from django.core.exceptions import NON_FIELD_ERRORS
from django.db import IntegrityError
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from pessoas.forms import CadastroForm, LoginForm
from pessoas.models import Contato, Evento, Pessoa, Usuario


class AgendaTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        contas = get_user_model()
        cls.dono = contas.objects.create_user('dono', password='Teste12345!')
        cls.outro = contas.objects.create_user('outro', password='Teste12345!')
        cls.admin = contas.objects.create_user('admin', is_staff=True)
        campos = {
            'tipo': 'F',
            'dt_inicio': timezone.make_aware(datetime(2026, 11, 20, 9)),
            'dt_fim': timezone.make_aware(datetime(2026, 11, 20, 10)),
        }
        cls.privado = Evento.objects.create(
            titulo='Evento privado',
            criador=cls.dono,
            **campos,
        )
        cls.geral = Evento.objects.create(
            titulo='Evento geral',
            criador=cls.dono,
            geral=True,
            **campos,
        )
        cls.legado = Evento.objects.create(titulo='Evento antigo', **campos)

    def setUp(self):
        self.client.force_login(self.dono)
        self.dados = {
            'titulo': 'Evento atualizado',
            'tipo': 'T',
            'dt_inicio': '2026-11-21T14:30',
            'dt_fim': '2026-11-21T15:30',
            'descricao': 'Descrição do evento',
        }

    def test_listagem_visibilidade_e_acoes(self):
        url = reverse('pessoas:agenda_usuario')
        resposta = self.client.get(url)
        self.assertContains(resposta, self.privado.titulo)
        self.assertContains(
            resposta,
            reverse(
                'pessoas:editar_evento',
                args=[self.privado.pk],
            ),
        )
        self.assertContains(resposta, 'container-fluid px-3 px-md-4')
        self.client.force_login(self.outro)
        resposta = self.client.get(url)
        self.assertContains(resposta, self.geral.titulo)
        self.assertNotContains(resposta, self.privado.titulo)
        self.assertNotContains(resposta, self.legado.titulo)
        self.assertNotContains(
            resposta,
            reverse(
                'pessoas:excluir_evento',
                args=[self.geral.pk],
            ),
        )

    def test_cadastro_vincula_criador_e_redireciona_para_agenda(self):
        resposta = self.client.post(
            reverse('pessoas:criar_evento'),
            self.dados,
        )
        self.assertRedirects(resposta, reverse('pessoas:agenda_usuario'))
        evento = Evento.objects.get(titulo=self.dados['titulo'])
        assert evento.criador == self.dono

    def test_edicao_exibe_datas_e_preserva_criador(self):
        url = reverse('pessoas:editar_evento', args=[self.privado.pk])
        resposta = self.client.get(url)
        self.assertContains(resposta, 'value="2026-11-20T09:00"')
        resposta = self.client.post(url, self.dados)
        self.assertRedirects(resposta, reverse('pessoas:agenda_usuario'))
        self.privado.refresh_from_db()
        assert self.privado.titulo == self.dados['titulo']
        assert self.privado.criador == self.dono

    def test_formulario_invalido_mantem_dados_e_nao_salva(self):
        dados = {**self.dados, 'dt_fim': '2026-11-20T09:00'}
        resposta = self.client.post(
            reverse('pessoas:editar_evento', args=[self.privado.pk]),
            dados,
        )
        assert resposta.status_code == HTTPStatus.OK
        self.assertContains(resposta, 'não pode ser anterior')
        self.assertContains(resposta, 'Evento atualizado')
        self.privado.refresh_from_db()
        assert self.privado.titulo == 'Evento privado'

    def test_exclusao_exige_post_e_csrf(self):
        url = reverse('pessoas:excluir_evento', args=[self.privado.pk])
        assert (
            self.client.get(url).status_code == HTTPStatus.METHOD_NOT_ALLOWED
        )
        protegido = Client(enforce_csrf_checks=True)
        protegido.force_login(self.dono)
        assert protegido.post(url).status_code == HTTPStatus.FORBIDDEN
        assert Evento.objects.filter(pk=self.privado.pk).exists()
        self.assertRedirects(
            self.client.post(url),
            reverse('pessoas:agenda_usuario'),
        )
        assert not Evento.objects.filter(pk=self.privado.pk).exists()

    def test_outro_usuario_nao_pode_alterar_ou_excluir(self):
        self.client.force_login(self.outro)
        for evento, esperado in ((self.geral, 403), (self.privado, 404)):
            for rota in ('editar_evento', 'excluir_evento'):
                resposta = self.client.post(
                    reverse('pessoas:' + rota, args=[evento.pk]),
                    self.dados,
                )
                assert resposta.status_code == esperado
        assert Evento.objects.filter(pk=self.geral.pk).exists()

    def test_administrador_gerencia_eventos_anteriores(self):
        self.client.force_login(self.admin)
        resposta = self.client.get(reverse('pessoas:agenda_usuario'))
        self.assertContains(resposta, self.legado.titulo)
        resposta = self.client.post(
            reverse('pessoas:editar_evento', args=[self.legado.pk]),
            self.dados,
        )
        self.assertRedirects(resposta, reverse('pessoas:agenda_usuario'))

    def test_exige_login_e_login_redireciona_para_agenda(self):
        self.client.logout()
        resposta = self.client.get(reverse('pessoas:agenda_usuario'))
        assert resposta.status_code == HTTPStatus.FOUND
        assert reverse('pessoas:login') in resposta.url
        resposta = self.client.post(
            reverse('pessoas:login'),
            {'login': 'dono', 'senha': 'Teste12345!'},
        )
        self.assertRedirects(resposta, reverse('pessoas:agenda_usuario'))

    def test_ordenacao_eventos(self):
        """
        Teste de ordenação de eventos
        """
        anterior = Evento.objects.create(
            titulo='Evento anterior',
            tipo=self.privado.tipo,
            criador=self.dono,
            dt_inicio=self.privado.dt_inicio - timedelta(days=1),
            dt_fim=self.privado.dt_fim - timedelta(days=1),
        )

        posterior = Evento.objects.create(
            titulo='Evento posterior',
            tipo=self.privado.tipo,
            criador=self.dono,
            dt_inicio=self.privado.dt_inicio + timedelta(days=1),
            dt_fim=self.privado.dt_fim + timedelta(days=1),
        )

        resposta = self.client.get(reverse('pessoas:agenda_usuario'))

        eventos = resposta.context['eventos']

        assert [evento.pk for evento in eventos] == [
            anterior.pk,
            self.privado.pk,
            self.geral.pk,
            posterior.pk,
        ]

    def test_agenda_eventos_visiveis(self):
        """
        Teste de agenda sem eventos visíveis (user não criou nenhum evento)
        """
        self.geral.geral = False
        self.geral.save(update_fields=['geral'])

        self.client.force_login(self.outro)

        resposta = self.client.get(reverse('pessoas:agenda_usuario'))

        assert resposta.status_code == HTTPStatus.OK

        pagina = resposta.context['pagina']
        assert pagina.paginator.count == 0
        assert not pagina.object_list

    def test_evento_geral_criador(self):
        evento = Evento.objects.create(
            titulo='Evento geral antigo',
            tipo=self.geral.tipo,
            dt_inicio=self.geral.dt_inicio,
            dt_fim=self.geral.dt_fim,
            geral=True,
            criador=None,
        )

        self.client.force_login(self.outro)

        resposta = self.client.get(reverse('pessoas:agenda_usuario'))

        eventos = {item.pk: item for item in resposta.context['eventos']}

        assert evento.pk in eventos
        assert eventos[evento.pk].pode_gerenciar is False

        self.client.force_login(self.admin)
        resposta = self.client.get(reverse('pessoas:agenda_usuario'))

        eventos = {item.pk: item for item in resposta.context['eventos']}

        assert evento.pk in eventos
        assert eventos[evento.pk].pode_gerenciar is True


class CadastroUsuarioViewTest(TestCase):
    def setUp(self):
        self.url = reverse('pessoas:cadastro_usuario')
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

    def test_acesso_pagina_cadastro(self):

        # Verifica se consegue acessar a URL
        resposta = self.client.get(self.url)
        assert resposta.status_code == HTTPStatus.OK

        # Verifica se o template correspondente tá correto
        self.assertTemplateUsed(
            resposta,
            'pessoas/cadastro_usuario.html',
        )

        # Verifica se a view disponibiliza o form vazio
        formulario = resposta.context['form']
        assert isinstance(formulario, CadastroForm)
        assert not formulario.is_bound

    def test_cadastro_valido(self):
        resposta = self.client.post(self.url, data=self.dados)

        self.assertRedirects(
            resposta, reverse('pessoas:inicio'), fetch_redirect_response=False
        )

        pessoa = Pessoa.objects.get(cpf=self.dados['cpf'])
        contato = Contato.objects.get(pessoa=pessoa)
        usuario = Usuario.objects.get(pessoa=pessoa)
        conta = usuario.conta

        assert pessoa.nome == self.dados['nome']
        assert contato.email == self.dados['email']
        assert contato.telefone == self.dados['telefone']
        assert conta.username == 'carlos.souza'

        assert Pessoa.objects.count() == 1
        assert Contato.objects.count() == 1
        assert Usuario.objects.count() == 1
        assert get_user_model().objects.count() == 1

    def test_senha_armazenada_corretamente(self):
        self.client.post(self.url, data=self.dados)

        conta = get_user_model().objects.get(username='carlos.souza')

        assert conta.password != self.dados['senha']
        assert conta.check_password(self.dados['senha'])

    def test_cadastro_invalido(self):
        self.dados['cpf'] = '12345678911'
        resposta = self.client.post(self.url, data=self.dados)

        assert resposta.status_code == HTTPStatus.OK
        formulario = resposta.context['form']
        assert formulario.has_error('cpf')

        assert not Pessoa.objects.exists()
        assert not Contato.objects.exists()
        assert not Usuario.objects.exists()
        assert not get_user_model().objects.exists()

    def test_mensagem_sucesso(self):
        resposta = self.client.post(
            self.url,
            data=self.dados,
        )

        mensagens = [
            str(mensagem) for mensagem in get_messages(resposta.wsgi_request)
        ]

        assert 'Cadastro realizado com sucesso!' in mensagens

    def test_username_duplicado(self):
        conta_existente = get_user_model().objects.create_user(
            username='carlos.souza'
        )

        resposta = self.client.post(self.url, data=self.dados)

        assert resposta.status_code == HTTPStatus.OK
        formulario = resposta.context['form']

        assert formulario.has_error(
            NON_FIELD_ERRORS,
            'cadastro_integridade',
        )

        assert not Pessoa.objects.exists()
        assert not Contato.objects.exists()
        assert not Usuario.objects.exists()

        assert get_user_model().objects.count() == 1
        assert get_user_model().objects.filter(pk=conta_existente.pk).exists()

    def test_rollback_cadastro(self):
        with patch.object(
            Usuario.objects,
            'create',
            side_effect=IntegrityError('Falha simulada'),
        ) as criar_usuario:
            resposta = self.client.post(
                self.url,
                data=self.dados,
            )

        assert resposta.status_code == HTTPStatus.OK

        formulario = resposta.context['form']

        assert formulario.has_error(
            NON_FIELD_ERRORS,
            'cadastro_integridade',
        ), formulario.errors

        criar_usuario.assert_called_once()

        assert not Pessoa.objects.exists()
        assert not Contato.objects.exists()
        assert not get_user_model().objects.exists()
        assert not Usuario.objects.exists()


class LoginUsuarioViewTest(TestCase):
    @classmethod
    # Cria uma conta de autenticação disponível para testes
    def setUpTestData(cls):
        cls.conta = get_user_model().objects.create_user(
            username='carlos.souza', password='SenhaTeste123!'
        )

    def setUp(self):
        self.url = reverse('pessoas:login')
        self.dados = {
            'login': 'carlos.souza',
            'senha': 'SenhaTeste123!',
        }

    def test_acesso_pagina_login(self):
        resposta = self.client.get(self.url)
        assert resposta.status_code == HTTPStatus.OK
        self.assertTemplateUsed(resposta, 'pessoas/login.html')

        formulario = resposta.context['form']

        assert isinstance(formulario, LoginForm)
        assert not formulario.is_bound  # Campos vazios
        assert SESSION_KEY not in self.client.session

    def test_login_valido(self):
        resposta = self.client.post(
            self.url,
            data=self.dados,
        )

        self.assertRedirects(
            resposta,
            reverse('pessoas:agenda_usuario'),
            fetch_redirect_response=False,
        )

        assert self.client.session[SESSION_KEY] == str(self.conta.pk)

    def test_senha_incorreta(self):
        self.dados['senha'] = 'SenhaIncorreta123!'

        resposta = self.client.post(self.url, data=self.dados)

        assert resposta.status_code == HTTPStatus.OK

        formulario = resposta.context['form']
        assert formulario.has_error(
            NON_FIELD_ERRORS,
            'credenciais_invalidas',
        )

        # Verifica se uma conexão autenticada nã foi estabelecida
        assert SESSION_KEY not in self.client.session

    def test_usuario_inexistente(self):
        self.dados['login'] = 'usuario.inexistente'
        resposta = self.client.post(self.url, data=self.dados)

        assert resposta.status_code == HTTPStatus.OK

        formulario = resposta.context['form']

        assert formulario.has_error(
            NON_FIELD_ERRORS,
            'credenciais_invalidas',
        )

        assert SESSION_KEY not in self.client.session

    def test_conta_desativada(self):
        self.conta.is_active = False
        self.conta.save(update_fields=['is_active'])

        resposta = self.client.post(
            self.url,
            data=self.dados,
        )

        assert resposta.status_code == HTTPStatus.OK

        formulario = resposta.context['form']

        assert formulario.has_error(
            NON_FIELD_ERRORS,
            'credenciais_invalidas',
        )

        assert SESSION_KEY not in self.client.session
        assert (
            get_user_model()
            .objects.filter(
                pk=self.conta.pk,
                is_active=False,
            )
            .exists()
        )

    def test_login_obrigatorio(self):
        self.dados['login'] = ''

        resposta = self.client.post(
            self.url,
            data=self.dados,
        )

        assert resposta.status_code == HTTPStatus.OK
        formulario = resposta.context['form']

        assert formulario.has_error('login', 'required')
        assert SESSION_KEY not in self.client.session

    def test_senha_obrigatoria(self):
        self.dados['senha'] = ''
        resposta = self.client.post(
            self.url,
            data=self.dados,
        )
        assert resposta.status_code == HTTPStatus.OK
        formulario = resposta.context['form']
        assert formulario.has_error('senha', 'required')
        assert SESSION_KEY not in self.client.session

    def test_senha_espacos_extremidades(self):
        senha = self.dados['senha']
        self.dados['senha'] = f' {senha} '

        resposta = self.client.post(self.url, data=self.dados)

        self.assertRedirects(
            resposta,
            reverse('pessoas:agenda_usuario'),
            fetch_redirect_response=False,
        )

        assert self.client.session[SESSION_KEY] == str(self.conta.pk)
