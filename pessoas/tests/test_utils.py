from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.test import TestCase

from pessoas.forms import CadastroForm
from pessoas.models import Contato, Pessoa, Usuario
from pessoas.utils import criar_cadastro_usuario, gera_usuario


@pytest.mark.parametrize(
    'nome',
    ['', ' ', 'Carlos', ' Carlos '],
)
def test_gera_usuario_nome_invalido(nome):
    with pytest.raises(
        ValueError,
        match='Informe o nome e pelo menos um sobrenome',
    ):
        gera_usuario(nome)


@pytest.mark.parametrize(
    ('nome', 'esperado'),
    [
        ('Carlos Souza', 'carlos.souza'),
        ('João Paulo da Silva', 'joao.silva'),
        ('  MARIA   SOUZA  ', 'maria.souza'),
        ('José Gonçalves', 'jose.goncalves'),
    ],
)
def test_gera_usuario_nome_valido(nome, esperado):
    assert gera_usuario(nome) == esperado


class CadastroUsuarioServiceTest(TestCase):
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

        self.formulario = CadastroForm(data=self.dados)
        assert self.formulario.is_valid(), self.formulario.errors

    def test_criar_cadastro_usuario(self):
        usuario = criar_cadastro_usuario(form=self.formulario)
        assert isinstance(usuario, Usuario)

        usuario.refresh_from_db()

        pessoa = usuario.pessoa
        conta = usuario.conta
        contato = Contato.objects.get(pessoa=pessoa)

        assert pessoa.nome == self.dados['nome']
        assert pessoa.cpf == self.dados['cpf']
        assert contato.email == self.dados['email']
        assert contato.telefone == self.dados['telefone']
        assert conta.username == 'carlos.souza'
        assert conta.check_password(self.dados['senha'])

    def test_username_duplicado(self):
        conta_existente = get_user_model().objects.create_user(
            username='carlos.souza'
        )

        with pytest.raises(IntegrityError):
            criar_cadastro_usuario(form=self.formulario)

        assert not Pessoa.objects.exists()
        assert not Contato.objects.exists()
        assert not Usuario.objects.exists()

        assert get_user_model().objects.count() == 1
        assert (
            get_user_model()
            .objects.filter(
                pk=conta_existente.pk,
            )
            .exists()
        )

    def test_rollback_cadastro(self):
        with (
            patch.object(
                Usuario.objects,
                'create',
                side_effect=IntegrityError('Falha simulada'),
            ) as criar_usuario,
            pytest.raises(IntegrityError, match='Falha simulada'),
        ):
            criar_cadastro_usuario(form=self.formulario)

        criar_usuario.assert_called_once()

        assert not Pessoa.objects.exists()
        assert not Contato.objects.exists()
        assert not get_user_model().objects.exists()
        assert not Usuario.objects.exists()
