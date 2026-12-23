from datetime import datetime, timedelta
from http import HTTPStatus
from unittest.mock import patch

from django.contrib.auth import SESSION_KEY, get_user_model
from django.contrib.auth.models import AnonymousUser
from django.contrib.messages import get_messages
from django.core.exceptions import NON_FIELD_ERRORS
from django.db import IntegrityError
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from pessoas.forms import CadastroForm, LoginForm
from pessoas.models import Contato, Evento, Pessoa, Usuario
from pessoas.views import _eventos_visiveis, _pode_gerenciar_evento

TOTAL_SLIDES_ESPERADOS = 3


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

    def _criar_eventos_paginacao(self, quantidade=20):
        return [
            Evento.objects.create(
                titulo=f'Evento extra {indice + 1}',
                tipo=self.privado.tipo,
                criador=self.dono,
                dt_inicio=self.privado.dt_inicio,
                dt_fim=self.privado.dt_fim,
            )
            for indice in range(quantidade)
        ]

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
        # Verificar redundância do teste
        resposta = self.client.post(
            reverse('pessoas:criar_evento'),
            self.dados,
        )
        self.assertRedirects(resposta, reverse('pessoas:agenda_usuario'))
        evento = Evento.objects.get(titulo=self.dados['titulo'])
        assert evento.criador == self.dono

    def test_edicao_exibe_datas_e_preserva_criador(self):
        # Verificar redundância do teste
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
        # Verificar redundância do teste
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
        # Verificar redundância do teste
        self.client.force_login(self.outro)
        for evento, esperado in ((self.geral, 403), (self.privado, 404)):
            for rota in ('editar_evento', 'excluir_evento'):
                resposta = self.client.post(
                    reverse('pessoas:' + rota, args=[evento.pk]),
                    self.dados,
                )
                assert resposta.status_code == esperado
        assert Evento.objects.filter(pk=self.geral.pk).exists()

    def test_administrador_visualiza_todos_eventos(self):
        self.client.force_login(self.admin)
        resposta = self.client.get(reverse('pessoas:agenda_usuario'))

        assert resposta.status_code == HTTPStatus.OK

        eventos = {evento.pk: evento for evento in resposta.context['eventos']}

        assert set(eventos) == {self.privado.pk, self.geral.pk, self.legado.pk}

        assert all(evento.pode_gerenciar for evento in eventos.values())

        self.assertContains(resposta, self.legado.titulo)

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

    def test_agenda_sem_eventos_visiveis(self):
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

    def test_evento_geral_sem_criador(self):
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

    def test_paginacao_eventos(self):
        eventos_por_pagina = 20
        quantidade_inicial = 2

        novos_eventos = self._criar_eventos_paginacao(
            quantidade=eventos_por_pagina
        )

        url = reverse('pessoas:agenda_usuario')

        primeira = self.client.get(url)
        segunda = self.client.get(url, {'pagina': 2})

        assert primeira.status_code == HTTPStatus.OK
        assert segunda.status_code == HTTPStatus.OK

        pagina1 = primeira.context['pagina']
        pagina2 = segunda.context['pagina']

        assert len(pagina1) == eventos_por_pagina
        assert len(pagina2) == quantidade_inicial

        assert pagina1.has_next()
        assert pagina2.has_previous()
        assert not pagina2.has_next()

        ids_esperados = [
            self.privado.pk,
            self.geral.pk,
        ]

        ids_esperados.extend(evento.pk for evento in novos_eventos)

        ids_obtidos = [evento.pk for evento in pagina1] + [
            evento.pk for evento in pagina2
        ]

        assert ids_obtidos == ids_esperados

    def test_pagina_invalida(self):
        self._criar_eventos_paginacao()

        resposta = self.client.get(
            reverse('pessoas:agenda_usuario'), {'pagina': 'abc'}
        )

        assert resposta.status_code == HTTPStatus.OK

        pagina = resposta.context['pagina']

        assert pagina.number == 1
        assert pagina.has_next()

    def test_pagina_inexistente(self):
        self._criar_eventos_paginacao()
        resposta = self.client.get(
            reverse('pessoas:agenda_usuario'),
            {'pagina': 999},
        )

        assert resposta.status_code == HTTPStatus.OK
        pagina = resposta.context['pagina']
        assert pagina.number == pagina.paginator.num_pages
        assert pagina.has_previous()
        assert not pagina.has_next()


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
        resposta = self.client.post(self.url, data=self.dados, follow=True)

        self.assertContains(
            resposta,
            'Cadastro realizado com sucesso!',
        )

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


class CriarEventoViewTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.conta = get_user_model().objects.create_user(
            username='carlos.souza',
            password='SenhaTeste123!',
        )

    def setUp(self):
        self.url = reverse('pessoas:criar_evento')
        self.client.force_login(self.conta)

        self.dados = {
            'titulo': 'Treinamento institucional',
            'tipo': Evento.TipoEvento.TREINAMENTO,
            'dt_inicio': '2027-01-10T08:00',
            'dt_fim': '2027-01-10T12:00',
            'geral': False,
            'descricao': 'Treinamento dos colaboradores.',
        }

    def test_acesso_pagina_criacao(self):
        resposta = self.client.get(self.url)

        assert resposta.status_code == HTTPStatus.OK

        self.assertTemplateUsed(
            resposta,
            'pessoas/criar_evento.html',
        )

        assert not resposta.context['form'].is_bound
        assert resposta.context['titulo'] == 'Novo evento'

    def test_acesso_sem_autenticacao(self):
        self.client.logout()
        resposta = self.client.get(self.url)

        self.assertRedirects(
            resposta,
            f'{reverse("pessoas:login")}?next={self.url}',
            fetch_redirect_response=False,
        )

    def test_cadastro_sem_autenticacao(self):
        self.client.logout()

        resposta = self.client.post(
            self.url,
            data=self.dados,
        )

        assert resposta.status_code == HTTPStatus.FOUND
        assert not Evento.objects.exists()

    def test_criacao_evento_privado(self):
        resposta = self.client.post(
            self.url,
            data=self.dados,
        )

        self.assertRedirects(
            resposta,
            reverse('pessoas:agenda_usuario'),
        )

        evento = Evento.objects.get(
            titulo=self.dados['titulo'],
        )

        assert evento.criador == self.conta
        assert not evento.geral
        assert evento.tipo == self.dados['tipo']
        assert evento.descricao == self.dados['descricao']

    def test_criacao_evento_geral(self):
        self.dados['geral'] = True

        resposta = self.client.post(
            self.url,
            data=self.dados,
        )

        self.assertRedirects(resposta, reverse('pessoas:agenda_usuario'))

        evento = Evento.objects.get(
            titulo=self.dados['titulo'],
        )

        assert evento.geral
        assert evento.criador == self.conta

    def test_cadastro_evento_invalido(self):
        self.dados['dt_fim'] = '2027-01-09T08:00'
        resposta = self.client.post(
            self.url,
            data=self.dados,
        )

        assert resposta.status_code == HTTPStatus.OK

        formulario = resposta.context['form']

        assert formulario.has_error('dt_fim')
        assert formulario['titulo'].value() == self.dados['titulo']
        assert not Evento.objects.exists()

    def test_manipulacao_criador(self):
        outra_conta = get_user_model().objects.create_user(
            username='maria.souza'
        )

        self.dados['criador'] = outra_conta.pk

        resposta = self.client.post(
            self.url,
            data=self.dados,
        )

        self.assertRedirects(resposta, reverse('pessoas:agenda_usuario'))

        evento = Evento.objects.get(
            titulo=self.dados['titulo'],
        )

        assert evento.criador == self.conta
        assert evento.criador != outra_conta

    def test_metodos_http_nao_permitidos(self):
        for metodo in ('PUT', 'PATCH', 'DELETE'):
            with self.subTest(metodo=metodo):
                resposta = self.client.generic(metodo, self.url)

                assert resposta.status_code == HTTPStatus.METHOD_NOT_ALLOWED

        assert not Evento.objects.exists()

    def test_mensagem_sucesso(self):
        resposta = self.client.post(self.url, data=self.dados)

        mensagens = [
            str(mensagem) for mensagem in get_messages(resposta.wsgi_request)
        ]

        assert 'Evento cadastrado com sucesso.' in mensagens

    def test_cadastro_sem_token_csrf(self):
        cliente = Client(enforce_csrf_checks=True)
        cliente.force_login(self.conta)

        resposta = cliente.post(self.url, data=self.dados)

        assert resposta.status_code == HTTPStatus.FORBIDDEN
        assert not Evento.objects.exists()

    def test_associacao_labels_campos(self):
        resposta = self.client.get(self.url)

        formulario = resposta.context['form']

        for campo in formulario.visible_fields():
            with self.subTest(campo=campo.name):
                self.assertContains(
                    resposta,
                    f'for="{campo.id_for_label}"',
                )


class EditarEventoViewTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        contas = get_user_model()

        cls.dono = contas.objects.create_user(username='carlos.souza')

        cls.outro = contas.objects.create_user(username='maria.souza')

        cls.admin = contas.objects.create_user(username='admin', is_staff=True)

        cls.evento = Evento.objects.create(
            titulo='Evento original',
            tipo=Evento.TipoEvento.TREINAMENTO,
            criador=cls.dono,
            dt_inicio=timezone.make_aware(datetime(2027, 1, 10, 8)),
            dt_fim=timezone.make_aware(datetime(2027, 1, 10, 12)),
            geral=False,
            descricao='Descricao original.',
        )

    def setUp(self):
        self.client.force_login(self.dono)

        self.url = reverse('pessoas:editar_evento', args=[self.evento.pk])

        self.dados = {
            'titulo': 'Evento atualizado',
            'tipo': Evento.TipoEvento.FERIAS,
            'dt_inicio': '2027-01-15T08:00',
            'dt_fim': '2027-01-20T12:00',
            'geral': True,
            'descricao': 'Descrição atualizada.',
        }

    def test_acesso_pagina_edicao(self):
        resposta = self.client.get(self.url)

        assert resposta.status_code == HTTPStatus.OK

        self.assertTemplateUsed(
            resposta,
            'pessoas/criar_evento.html',
        )

        assert resposta.context['titulo'] == 'Editar evento'

        formulario = resposta.context['form']

        assert not formulario.is_bound
        assert formulario.instance.pk == self.evento.pk

    def test_formulario_dados_existentes(self):
        resposta = self.client.get(self.url)
        formulario = resposta.context['form']

        assert formulario.initial['titulo'] == self.evento.titulo
        assert formulario.initial['tipo'] == self.evento.tipo
        assert formulario.initial['descricao'] == self.evento.descricao
        assert not formulario.initial['geral']

        self.assertContains(resposta, 'value="2027-01-10T08:00"')

        self.assertContains(resposta, 'value="2027-01-10T12:00"')

    def test_edicao_valida(self):
        resposta = self.client.post(self.url, data=self.dados)

        self.assertRedirects(
            resposta,
            reverse('pessoas:agenda_usuario'),
        )

        self.evento.refresh_from_db()

        assert self.evento.titulo == self.dados['titulo']
        assert self.evento.tipo == self.dados['tipo']
        assert self.evento.descricao == self.dados['descricao']
        assert self.evento.geral

        assert self.evento.dt_inicio == timezone.make_aware(
            datetime(2027, 1, 15, 8)
        )

        assert self.evento.dt_fim == timezone.make_aware(
            datetime(2027, 1, 20, 12)
        )

        assert self.evento.criador == self.dono
        assert Evento.objects.count() == 1

    def test_manipulacao_criador(self):
        self.dados['criador'] = self.outro.pk

        resposta = self.client.post(
            self.url,
            data=self.dados,
        )

        self.assertRedirects(
            resposta,
            reverse('pessoas:agenda_usuario'),
        )

        self.evento.refresh_from_db()

        assert self.evento.criador == self.dono
        assert self.evento.criador != self.outro
        assert self.evento.titulo == self.dados['titulo']

    def test_edicao_invalida(self):
        self.dados['dt_fim'] = '2027-01-14T08:00'
        resposta = self.client.post(self.url, data=self.dados)

        assert resposta.status_code == HTTPStatus.OK

        formulario = resposta.context['form']

        assert formulario.has_error('dt_fim')
        assert formulario['titulo'].value() == self.dados['titulo']

        self.evento.refresh_from_db()

        assert self.evento.titulo == 'Evento original'
        assert self.evento.descricao == 'Descricao original.'
        assert self.evento.criador == self.dono
        assert not self.evento.geral

        self.assertContains(resposta, 'não pode ser anterior')
        self.assertContains(resposta, self.dados['titulo'])

    def test_edicao_administrador(self):
        self.client.force_login(self.admin)
        resposta = self.client.post(
            self.url,
            data=self.dados,
        )

        self.assertRedirects(
            resposta,
            reverse('pessoas:agenda_usuario'),
        )

        self.evento.refresh_from_db()

        assert self.evento.titulo == self.dados['titulo']
        assert self.evento.criador == self.dono

    def test_administrator_edita_evento_sem_criador(self):
        self.evento.criador = None
        self.evento.save(update_fields=['criador'])
        self.client.force_login(self.admin)

        resposta = self.client.post(
            self.url,
            data=self.dados,
        )

        self.assertRedirects(
            resposta,
            reverse('pessoas:agenda_usuario'),
        )

        self.evento.refresh_from_db()

        assert self.evento.titulo == self.dados['titulo']
        assert self.evento.criador is None

    def test_edicao_evento_geral_terceiros(self):
        self.evento.geral = True
        self.evento.save(update_fields=['geral'])

        self.client.force_login(self.outro)

        resposta = self.client.get(self.url)
        assert resposta.status_code == HTTPStatus.FORBIDDEN

        resposta = self.client.post(self.url, data=self.dados)

        assert resposta.status_code == HTTPStatus.FORBIDDEN

        self.evento.refresh_from_db()

        assert self.evento.titulo == 'Evento original'
        assert self.evento.criador == self.dono

    def test_edicao_evento_privado_terceiros(self):
        self.client.force_login(self.outro)

        resposta = self.client.get(self.url)
        assert resposta.status_code == HTTPStatus.NOT_FOUND

        resposta = self.client.post(
            self.url,
            data=self.dados,
        )

        assert resposta.status_code == HTTPStatus.NOT_FOUND

        self.evento.refresh_from_db()

        assert self.evento.titulo == 'Evento original'
        assert self.evento.criador == self.dono

    def test_edicao_evento_inexistente(self):
        url = reverse('pessoas:editar_evento', args=[self.evento.pk + 1])

        resposta = self.client.get(url)
        assert resposta.status_code == HTTPStatus.NOT_FOUND

        resposta = self.client.post(url, data=self.dados)
        assert resposta.status_code == HTTPStatus.NOT_FOUND

    def test_edicao_sem_autenticacao(self):
        self.client.logout()

        destino = f'{reverse("pessoas:login")}?next={self.url}'

        resposta = self.client.get(self.url)

        self.assertRedirects(
            resposta,
            destino,
            fetch_redirect_response=False,
        )

        resposta = self.client.post(
            self.url,
            data=self.dados,
        )

        self.assertRedirects(
            resposta,
            destino,
            fetch_redirect_response=False,
        )

        self.evento.refresh_from_db()

        assert self.evento.titulo == 'Evento original'

    def test_metodos_http_nao_permitidos(self):
        for metodo in ('PUT', 'PATCH', 'DELETE'):
            with self.subTest(metodo=metodo):
                resposta = self.client.generic(metodo, self.url)

                assert resposta.status_code == HTTPStatus.METHOD_NOT_ALLOWED

        self.evento.refresh_from_db()

        assert self.evento.titulo == 'Evento original'
        assert self.evento.criador == self.dono

    def test_mensagem_sucesso(self):
        resposta = self.client.post(
            self.url,
            data=self.dados,
        )

        mensagens = [
            str(mensagem) for mensagem in get_messages(resposta.wsgi_request)
        ]

        assert 'Evento atualizado com sucesso.' in mensagens

    def test_edicao_sem_token_csrf(self):
        cliente = Client(enforce_csrf_checks=True)
        cliente.force_login(self.dono)

        resposta = cliente.post(
            self.url,
            data=self.dados,
        )

        assert resposta.status_code == HTTPStatus.FORBIDDEN

        self.evento.refresh_from_db()

        assert self.evento.titulo == 'Evento original'
        assert self.evento.criador == self.dono
        assert self.evento.descricao == 'Descricao original.'
        assert not self.evento.geral


class ExcluirEventoViewTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        contas = get_user_model()

        cls.dono = contas.objects.create_user(username='carlos.souza')

        cls.outro = contas.objects.create_user(username='maria.souza')

        cls.admin = contas.objects.create_user(
            username='admin',
            is_staff=True,
        )

        campos = {
            'tipo': Evento.TipoEvento.TREINAMENTO,
            'dt_inicio': timezone.make_aware(datetime(2027, 1, 10, 8)),
            'dt_fim': timezone.make_aware(datetime(2027, 1, 10, 12)),
        }

        cls.privado = Evento.objects.create(
            titulo='Evento privado',
            criador=cls.dono,
            **campos,
        )

        cls.geral = Evento.objects.create(
            titulo='Evento geral', criador=cls.dono, geral=True, **campos
        )

        cls.legado = Evento.objects.create(
            titulo='Evento sem criador',
            **campos,
        )

    def setUp(self):
        self.client.force_login(self.dono)

        self.url = reverse('pessoas:excluir_evento', args=[self.privado.pk])

    def test_exclusao_evento_privado(self):

        resposta = self.client.post(self.url)
        self.assertRedirects(
            resposta,
            reverse('pessoas:agenda_usuario'),
        )

        assert not Evento.objects.filter(pk=self.privado.pk).exists()

        assert Evento.objects.filter(pk=self.geral.pk).exists()

        assert Evento.objects.filter(pk=self.legado.pk).exists()

    def test_exclusao_evento_geral(self):
        url = reverse(
            'pessoas:excluir_evento',
            args=[self.geral.pk],
        )

        resposta = self.client.post(url)

        self.assertRedirects(
            resposta,
            reverse('pessoas:agenda_usuario'),
        )

        assert not Evento.objects.filter(pk=self.geral.pk).exists()

    def test_exclusao_administrador(self):
        self.client.force_login(self.admin)
        resposta = self.client.post(self.url)

        self.assertRedirects(resposta, reverse('pessoas:agenda_usuario'))

        assert not Evento.objects.filter(pk=self.privado.pk).exists()

    def test_administrador_exclui_evento_sem_criador(self):
        self.client.force_login(self.admin)
        url = reverse('pessoas:excluir_evento', args=[self.legado.pk])

        resposta = self.client.post(url)

        self.assertRedirects(
            resposta,
            reverse('pessoas:agenda_usuario'),
        )

        assert not Evento.objects.filter(pk=self.legado.pk).exists()

    def test_mensagem_sucesso(self):
        resposta = self.client.post(self.url)

        mensagens = [
            str(mensagem) for mensagem in get_messages(resposta.wsgi_request)
        ]

        assert 'Evento excluído com sucesso.' in mensagens

    def test_exclusao_evento_geral_terceiros(self):
        self.client.force_login(self.outro)

        url = reverse(
            'pessoas:excluir_evento',
            args=[self.geral.pk],
        )

        resposta = self.client.post(url)

        assert resposta.status_code == HTTPStatus.FORBIDDEN

        assert Evento.objects.filter(pk=self.geral.pk).exists()

    def test_exclusao_evento_privado_terceiros(self):
        self.client.force_login(self.outro)

        resposta = self.client.post(self.url)

        assert resposta.status_code == HTTPStatus.NOT_FOUND

        assert Evento.objects.filter(pk=self.privado.pk).exists()

    def test_exclusao_evento_inexistente(self):
        pk_inexistente = (
            max(self.privado.pk, self.geral.pk, self.legado.pk) + 1
        )

        url = reverse(
            'pessoas:excluir_evento',
            args=[pk_inexistente],
        )

        resposta = self.client.post(url)
        assert resposta.status_code == HTTPStatus.NOT_FOUND

    def test_exclusao_sem_autenticacao(self):
        self.client.logout()

        resposta = self.client.post(self.url)
        self.assertRedirects(
            resposta,
            f'{reverse("pessoas:login")}?next={self.url}',
            fetch_redirect_response=False,
        )

        assert Evento.objects.filter(pk=self.privado.pk).exists()

    def test_metodos_http_nao_permitidos(self):
        metodos = ('GET', 'PUT', 'PATCH', 'DELETE', 'HEAD', 'OPTIONS')

        for metodo in metodos:
            with self.subTest(metodo=metodo):
                resposta = self.client.generic(metodo, self.url)

                assert resposta.status_code == HTTPStatus.METHOD_NOT_ALLOWED

                assert Evento.objects.filter(pk=self.privado.pk).exists()

    def test_exclusao_sem_token_csrf(self):
        cliente = Client(enforce_csrf_checks=True)
        cliente.force_login(self.dono)

        resposta = cliente.post(self.url)

        assert resposta.status_code == HTTPStatus.FORBIDDEN
        assert Evento.objects.filter(pk=self.privado.pk).exists()


class PermissoesEventoTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.dono = get_user_model().objects.create_user(
            username='carlos.souza'
        )

        campos = {
            'tipo': Evento.TipoEvento.TREINAMENTO,
            'dt_inicio': timezone.make_aware(datetime(2027, 1, 10, 8)),
            'dt_fim': timezone.make_aware(datetime(2027, 1, 10, 12)),
        }

        cls.evento = Evento.objects.create(
            titulo='Evento geral', criador=cls.dono, geral=True, **campos
        )

        cls.legado = Evento.objects.create(
            titulo='Evento sem criador', **campos
        )

    def _verificar_sem_acesso(self, usuario):
        assert not _eventos_visiveis(usuario).exists()

        assert not _pode_gerenciar_evento(usuario, self.evento)

        assert not _pode_gerenciar_evento(usuario, self.legado)

    def test_usuario_anonimo(self):
        usuario = AnonymousUser()

        self._verificar_sem_acesso(usuario)

    def test_usuario_desativado(self):
        self.dono.is_active = False

        for administrador in (False, True):
            with self.subTest(administrador=administrador):
                self.dono.is_staff = administrador

                self._verificar_sem_acesso(self.dono)

    def test_usuario_nao_persistido(self):
        usuario = get_user_model()(
            username='usuario.temporario',
        )

        assert usuario.pk is None
        self._verificar_sem_acesso(usuario)


class InicioViewTest(TestCase):
    def test_acesso_pagina_inicial(self):
        resposta = self.client.get(reverse('pessoas:inicio'))

        assert resposta.status_code == HTTPStatus.OK

        self.assertTemplateUsed(resposta, 'pessoas/inicio.html')

        slides = resposta.context['slides']
        assert len(slides) == TOTAL_SLIDES_ESPERADOS
        for slide in slides:
            assert slide['arquivo']
            assert slide['descricao']
            assert slide['largura'] > 0
            assert slide['altura'] > 0

    def test_navegacao_usuario_anonimo(self):
        resposta = self.client.get(reverse('pessoas:inicio'))

        self.assertContains(resposta, reverse('pessoas:login'))

        self.assertContains(
            resposta,
            reverse('pessoas:cadastro_usuario'),
        )

        self.assertNotContains(resposta, reverse('pessoas:agenda_usuario'))

    def test_navegacao_usuario_autenticado(self):
        conta = get_user_model().objects.create_user(
            username='carlos.souza',
        )

        self.client.force_login(conta)

        resposta = self.client.get(reverse('pessoas:inicio'))

        self.assertContains(
            resposta,
            reverse('pessoas:agenda_usuario'),
        )

        self.assertNotContains(
            resposta,
            reverse('pessoas:login'),
        )

        self.assertNotContains(resposta, reverse('pessoas:cadastro_usuario'))


class LogoutUsuarioViewTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.conta = get_user_model().objects.create_user(
            username='carlos.souza',
            password='SenhaTeste123!',
        )

    def setUp(self):
        self.url = reverse('pessoas:logout')
        self.client.force_login(self.conta)

    def test_logout_valido(self):
        assert SESSION_KEY in self.client.session

        resposta = self.client.post(self.url)

        self.assertRedirects(
            resposta,
            reverse('pessoas:inicio'),
            fetch_redirect_response=False,
        )

        assert SESSION_KEY not in self.client.session

    def test_logout_preserva_conta(self):
        self.client.post(self.url)

        self.conta.refresh_from_db()

        assert self.conta.is_active

        assert get_user_model().objects.filter(pk=self.conta.pk).exists()

        assert self.conta.check_password('SenhaTeste123!')

    def test_acesso_agenda_apos_logout(self):
        self.client.post(self.url)

        url_agenda = reverse('pessoas:agenda_usuario')

        resposta = self.client.get(url_agenda)

        self.assertRedirects(
            resposta,
            f'{reverse("pessoas:login")}?next={url_agenda}',
            fetch_redirect_response=False,
        )

    def test_mensagem_sucesso(self):
        resposta = self.client.post(
            self.url,
            follow=True,
        )

        self.assertContains(
            resposta,
            'Sessão encerrada com sucesso.',
        )

    def test_metodos_http_nao_permitidos(self):
        metodos = ('GET', 'PUT', 'PATCH', 'DELETE', 'HEAD', 'OPTIONS')

        for metodo in metodos:
            with self.subTest(metodo=metodo):
                resposta = self.client.generic(
                    metodo,
                    self.url,
                )

                assert resposta.status_code == HTTPStatus.METHOD_NOT_ALLOWED

                assert SESSION_KEY in self.client.session
