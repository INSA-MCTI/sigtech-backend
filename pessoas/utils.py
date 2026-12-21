# Create your views here.
import unicodedata

from django.contrib.auth import get_user_model
from django.db import transaction

from .models import Contato, Usuario

User = get_user_model()


def gera_usuario(nome_completo):
    """
    Cria o nome de usuário no sistema: <nome>.<sobrenome>
    """
    partes = nome_completo.strip().split()

    NUMERO_PARTES = 2

    if len(partes) < NUMERO_PARTES:
        raise ValueError('Informe o nome e pelo menos um sobrenome')

    nome = partes[0]
    sobrenome = partes[-1]
    texto = f'{nome}.{sobrenome}'.lower()

    texto = unicodedata.normalize('NFKD', texto)
    texto = ''.join(
        caractere
        for caractere in texto
        if not unicodedata.combining(caractere)
    )

    return texto


def criar_cadastro_usuario(form) -> Usuario:
    """
    Realiza o cadastro completo a partir de um formulário validado.
    """
    cleaned = form.cleaned_data
    with transaction.atomic():
        pessoa = form.save()
        Contato.objects.create(
            pessoa=pessoa, email=cleaned['email'], telefone=cleaned['telefone']
        )

        nome_usuario = gera_usuario(pessoa.nome)
        conta_user = User.objects.create_user(
            username=nome_usuario,
            email=cleaned['email'],
            password=cleaned['senha'],
            first_name=pessoa.nome,
        )

        return Usuario.objects.create(pessoa=pessoa, conta=conta_user)
