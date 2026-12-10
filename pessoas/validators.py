from django.core.exceptions import ValidationError

CPF_TAMANHO = 11
CPF_LIMITE_RESTO = 2


def validar_cpf(cpf: str) -> None:
    """Valida o CPF fornecido."""

    if len(cpf) != CPF_TAMANHO:
        raise ValidationError('O CPF deve ter exatamente 11 dígitos.')

    if not cpf.isascii() or not cpf.isdigit():
        raise ValidationError('O CPF deve conter apenas números.')

    if len(set(cpf)) == 1:
        raise ValidationError('O CPF não pode ter todos os dígitos iguais.')

    # Cálculo de digitos verificadores
    for tamanho in (9, 10):
        soma = sum(
            int(cpf[indice]) * peso
            for indice, peso in enumerate(range(tamanho + 1, 1, -1))
        )
        resto = soma % 11
        digito = 0 if resto < CPF_LIMITE_RESTO else 11 - resto
        if int(cpf[tamanho]) != digito:
            raise ValidationError('O CPF informado é inválido.')
