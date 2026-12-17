from datetime import date

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.utils import timezone

CPF_TAMANHO = 11
CPF_LIMITE_RESTO = 2

TELEFONE_TAMANHOS = (10, 11)

RAMAL_TAMANHO_MAXIMO = 4

DOMINIO_EMAIL_INSTITUCIONAL = '@insa.gov.br'

NOME_MINIMO_PARTES = 2

CEP_TAMANHO = 8

LOGIN_TAMANHO_MAXIMO = (
    get_user_model()
    ._meta.get_field(get_user_model().USERNAME_FIELD)
    .max_length
)


def validar_cpf(cpf: str) -> None:
    """
    Valida o CPF fornecido.
    """

    if len(cpf) != CPF_TAMANHO:
        raise ValidationError(
            'O CPF deve ter exatamente 11 dígitos.',
            code='cpf_tamanho_invalido',
        )

    if not cpf.isascii() or not cpf.isdigit():
        raise ValidationError(
            'O CPF deve conter apenas números.',
            code='cpf_digitos_invalidos',
        )

    if len(set(cpf)) == 1:
        raise ValidationError(
            'O CPF não pode ter todos os dígitos iguais.',
            code='cpf_digitos_iguais',
        )

    # Cálculo de digitos verificadores
    for tamanho in (9, 10):
        soma = sum(
            int(cpf[indice]) * peso
            for indice, peso in enumerate(range(tamanho + 1, 1, -1))
        )
        resto = soma % 11
        digito = 0 if resto < CPF_LIMITE_RESTO else 11 - resto
        if int(cpf[tamanho]) != digito:
            raise ValidationError(
                'O CPF informado é inválido.', code='cpf_invalido'
            )


def validar_data_nascimento(data_nascimento: date) -> None:
    """
    Valida a data de nascimento informada.
    """
    # localdate() retorna a data atual no fuso horário local
    if data_nascimento > timezone.localdate():
        raise ValidationError(
            'A data de nascimento não pode ser futura',
            code='data_nascimento_futura',
        )


def validar_telefone(telefone: str) -> None:
    """
    Valida o formato do número de telefone
    """
    if not telefone.isascii() or not telefone.isdigit():
        raise ValidationError(
            'O telefone deve conter apenas números.',
            code='telefone_digitos_invalidos',
        )
    if len(telefone) not in TELEFONE_TAMANHOS:
        raise ValidationError(
            'O telefone deve ter 10 ou 11 dígitos.',
            code='telefone_tamanho_invalido',
        )


def validar_ramal(ramal: str) -> None:
    """
    Valida o formato do ramal informado
    """
    if not ramal.isascii() or not ramal.isdigit():
        raise ValidationError(
            'O ramal deve conter apenas números.',
            code='ramal_digitos_invalidos',
        )


def validar_cep(cep: str) -> None:
    """Valida o formato do CEP"""

    if not cep.isascii() or not cep.isdigit():
        raise ValidationError(
            'O CEP deve conter apenas números.',
            code='cep_digitos_invalidos',
        )

    if len(cep) != CEP_TAMANHO:
        raise ValidationError(
            'O CEP deve ter exatamente 8 digitos.',
            code='cep_tamanho_invalido',
        )
