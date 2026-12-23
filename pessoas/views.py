# Create your views here.

from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth import login as auth_login
from django.contrib.auth import logout as auth_logout
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError
from django.db.models import Q
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from pessoas.forms import CadastroForm, EventoForm, LoginForm
from pessoas.models import Evento
from pessoas.utils import criar_cadastro_usuario

User = get_user_model()

EVENTOS_POR_PAGINA = 20


def cadastro_usuario(request):
    """
    Faz o cadastro do usuário
    """

    form = CadastroForm(request.POST if request.method == 'POST' else None)

    if request.method == 'POST' and form.is_valid():
        try:
            criar_cadastro_usuario(form=form)

        except IntegrityError:
            form.add_error(
                None,
                ValidationError(
                    'Não foi possível concluir o cadastro',
                    code='cadastro_integridade',
                ),
            )
        else:
            messages.success(
                request,
                'Cadastro realizado com sucesso!',
            )
            return redirect('pessoas:inicio')

    return render(request, 'pessoas/cadastro_usuario.html', {'form': form})


def _eventos_visiveis(usuario):
    eventos = Evento.objects.select_related('criador')

    if (
        not usuario.is_authenticated
        or not usuario.is_active
        or usuario.pk is None
    ):
        return eventos.none()

    if not usuario.is_staff:
        eventos = eventos.filter(Q(criador=usuario) | Q(geral=True))
    return eventos.order_by('dt_inicio', 'pk')


def _pode_gerenciar_evento(usuario, evento):
    if (
        not usuario.is_authenticated
        or not usuario.is_active
        or usuario.pk is None
    ):
        return False
    return usuario.is_staff or evento.criador_id == usuario.pk


@login_required(login_url='pessoas:login')
def agenda_usuario(request):
    pagina = Paginator(
        _eventos_visiveis(request.user), EVENTOS_POR_PAGINA
    ).get_page(request.GET.get('pagina'))
    for evento in pagina:
        evento.pode_gerenciar = _pode_gerenciar_evento(request.user, evento)
    return render(
        request,
        'pessoas/agenda_usuario.html',
        {
            'eventos': pagina,
            'pagina': pagina,
        },
    )


@login_required(login_url='pessoas:login')
@require_http_methods(['GET', 'POST'])  # Restringe metodos aceitos pela view
def criar_evento(request):
    """
    Permite que um usuário autenticado cadastre um evento
    """

    form = EventoForm(request.POST if request.method == 'POST' else None)

    if request.method == 'POST' and form.is_valid():
        evento = form.save(commit=False)
        evento.criador = request.user
        evento.save()

        messages.success(
            request,
            'Evento cadastrado com sucesso.',
        )

        return redirect('pessoas:agenda_usuario')

    return render(
        request,
        'pessoas/criar_evento.html',
        {
            'form': form,
            'titulo': 'Novo evento',
        },
    )


@login_required(login_url='pessoas:login')
@require_http_methods(['GET', 'POST'])
def editar_evento(request, pk):
    """
    Permite a edição de um evento por um usuário autorizado.
    """

    evento = get_object_or_404(_eventos_visiveis(request.user), pk=pk)

    if not _pode_gerenciar_evento(request.user, evento):
        return HttpResponseForbidden('Você não pode editar este evento.')

    form = EventoForm(
        request.POST if request.method == 'POST' else None,
        instance=evento,
    )

    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Evento atualizado com sucesso.')
        return redirect('pessoas:agenda_usuario')

    return render(
        request,
        'pessoas/criar_evento.html',
        {
            'form': form,
            'titulo': 'Editar evento',
        },
    )


@login_required(login_url='pessoas:login')
@require_POST
def excluir_evento(request, pk):
    """
    Permite a exclusão de um evento por um usuário autorizado
    """
    evento = get_object_or_404(_eventos_visiveis(request.user), pk=pk)

    if not _pode_gerenciar_evento(request.user, evento):
        return HttpResponseForbidden('Você não pode excluir este evento.')

    evento.delete()
    messages.success(request, 'Evento excluído com sucesso.')
    return redirect('pessoas:agenda_usuario')


def evento_ferias(request):
    return render(request, 'pessoas/evento_ferias.html')


def login_usuario(request):
    """
    Rever Esse tópico
    """

    form = LoginForm(request.POST if request.method == 'POST' else None)

    if form.is_valid() and request.method == 'POST':
        login = form.cleaned_data['login']
        senha = form.cleaned_data['senha']

        usuario = authenticate(request, username=login, password=senha)

        if usuario is not None and usuario.is_active:
            auth_login(request, usuario)
            return redirect('pessoas:agenda_usuario')

        form.add_error(
            None,
            ValidationError('Dados Invalidos', code='credenciais_invalidas'),
        )

    return render(request, 'pessoas/login.html', {'form': form})


def perfil_detalhado(request):
    return render(request, 'pessoas/perfil_detalhado.html')


def index_pessoas(request):
    # Imagens institucionais fornecidas para a homepage.
    slides = [
        {
            'arquivo': 'image-7924-5be4df8e86e0157a2af626abdf7ba702.jpeg',
            'descricao': 'Vista aérea do campus do INSA.',
            'largura': 2045,
            'altura': 498,
        },
        {
            'arquivo': 'image-1133-2e637fa0be79bacc7a8fa3fb2ec14faf.png',
            'descricao': 'Fachada de um edifício do INSA.',
            'largura': 1133,
            'altura': 383,
        },
        {
            'arquivo': 'image-1088-3030790fd9cab9425c0c93a2b2407ca8.png',
            'descricao': (
                'Áreas de atuação do INSA: ciência e tecnologia de alimentos,'
                'biodiversidade, desertificação, energia, gestão da informação'
                'e popularização da ciência, recursos hídricos, sistemas de'
                'produção animal e vegetal, solos e mineralogia e inovação.'
            ),
            'largura': 1088,
            'altura': 562,
            'conter': True,
        },
    ]
    return render(request, 'pessoas/inicio.html', {'slides': slides})


@login_required(login_url='pessoas:login')
@require_POST
def logout_usuario(request):
    """Encerra a sessão do usuário autenticado."""
    auth_logout(request)
    messages.success(request, 'Sessão encerrada com sucesso.')
    return redirect('pessoas:inicio')
