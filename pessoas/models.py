from django.conf import settings
from django.db import models

from core.models import EntidadeBase
from pessoas.validators import (
    RAMAL_TAMANHO_MAXIMO,
    validar_cpf,
    validar_data_nascimento,
    validar_telefone,
)


class Evento(EntidadeBase):
    class TipoEvento(models.TextChoices):
        LICENCA = 'L', 'Licença'
        TREINAMENTO = 'T', 'Treinamento'
        FERIAS = 'F', 'Férias'

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(dt_fim__gte=models.F('dt_inicio')),
                name='evento_data_fim_maior_igual_inicio',
            )
        ]

    titulo = models.CharField(max_length=100)
    tipo = models.CharField(max_length=1, choices=TipoEvento.choices)
    criador = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='eventos_criados',
    )
    dt_inicio = models.DateTimeField(verbose_name='Data Inicial')
    dt_fim = models.DateTimeField(verbose_name='Data Final')
    geral = models.BooleanField(default=False)
    descricao = models.TextField(blank=True)

    def __str__(self):
        """Retorna a representação textual do evento."""
        return self.titulo


class Contato(EntidadeBase):
    """
    Modelo que representa um contato. Cria a
    tabela contatos e coloca como FK a tabela Pessoa
    """

    pessoa = models.ForeignKey(
        'Pessoa', on_delete=models.CASCADE, related_name='contatos'
    )
    telefone = models.CharField(
        max_length=11, unique=True, validators=[validar_telefone]
    )
    ramal = models.CharField(
        # Se o campo tiver vázio, validação não é executada
        max_length=RAMAL_TAMANHO_MAXIMO,
        blank=True,
        null=True,
    )
    email = models.EmailField(unique=True)

    def __str__(self):
        """
        Retorna a representação textual do contato.
        """
        return f'{self.pessoa.nome} - {self.email}'


class SituacaoVinculoEnum(models.TextChoices):
    """
    Enumeração para representar a situação do vínculo de uma pessoa.
    """

    ATIVO = 'A', 'Ativo'
    INATIVO = 'I', 'Inativo'
    LICENCA = 'S', 'Licenca'


class Vinculo(EntidadeBase):
    """
    Modelo que representa o vínculo de uma pessoa.
    Enumeração para representar o vínculo de trabalho de uma pessoa.
    """

    class VinculoTrabalhoEnum(models.TextChoices):
        ESTAGIARIO = 'E', 'Estagiário'
        TERCEIRIZADO = 'T', 'Terceirizado'
        SERVIDOR = 'S', 'Servidor'

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(data_fim__isnull=True)
                    | models.Q(data_fim__gte=models.F('data_inicio'))
                ),
                name='vinculo_data_fim_maior_igual_inicio',
            ),
        ]

    pessoa = models.ForeignKey(
        'Pessoa', on_delete=models.CASCADE, related_name='vinculos'
    )
    tipo_vinculo = models.CharField(
        max_length=1, choices=VinculoTrabalhoEnum.choices
    )
    situacao = models.CharField(
        max_length=1, choices=SituacaoVinculoEnum.choices
    )
    data_inicio = models.DateField()
    # Permite deixar o vínculo em aberto
    data_fim = models.DateField(blank=True, null=True)

    def __str__(self) -> str:
        """
        Retorna a representação textual do vínculo.
        """
        return f'{self.pessoa.nome} - {self.get_tipo_vinculo_display()}'


class TitulacaoEnum(models.TextChoices):
    """
    Enumeração para representar a titulação de uma pessoa.
    """

    TECNICO = 'T', 'Técnico'
    ESPECIALIZACAO = 'E', 'Especialização'
    MESTRADO = 'M', 'Mestrado'
    DOUTORADO = 'D', 'Doutorado'


class EscolaridadeEnum(models.TextChoices):
    """
    Enumeração para representar a escolaridade de uma pessoa.
    """

    ENSINO_MEDIO_COMPLETO = 'M', 'Médio Completo'
    ENSINO_SUPERIOR_COMPLETO = 'S', 'Superior Completo'


class Endereco(EntidadeBase):
    """
    Modelo que representa um endereço.
    """

    pessoa = models.ForeignKey(
        'Pessoa',
        on_delete=models.CASCADE,
        related_name='enderecos',
    )
    cep = models.CharField(max_length=8)
    logradouro = models.CharField(max_length=255)
    numero = models.CharField(max_length=10)
    complemento = models.CharField(max_length=255, blank=True, null=True)
    bairro = models.CharField(max_length=100)
    cidade = models.CharField(max_length=100)
    estado = models.CharField(max_length=2)


class Formacao(EntidadeBase):
    """
    Modelo que representa a formação acadêmica de uma pessoa.
    """

    # Pessoa associada com o maior grau e titulação acadêmica
    pessoa = models.OneToOneField(
        'Pessoa',
        on_delete=models.CASCADE,
        related_name='formacao',
    )
    escolaridade = models.CharField(
        max_length=1, choices=EscolaridadeEnum.choices
    )
    titulacao = models.CharField(
        max_length=1, choices=TitulacaoEnum.choices, blank=True
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(escolaridade__in=EscolaridadeEnum.values)
                    & (
                        models.Q(titulacao='')
                        | models.Q(
                            titulacao=TitulacaoEnum.TECNICO,
                            escolaridade__in=[
                                EscolaridadeEnum.ENSINO_MEDIO_COMPLETO,
                                EscolaridadeEnum.ENSINO_SUPERIOR_COMPLETO,
                            ],
                        )
                        | models.Q(
                            titulacao__in=[
                                TitulacaoEnum.ESPECIALIZACAO,
                                TitulacaoEnum.MESTRADO,
                                TitulacaoEnum.DOUTORADO,
                            ],
                            escolaridade=(
                                EscolaridadeEnum.ENSINO_SUPERIOR_COMPLETO
                            ),
                        )
                    )
                ),
                name='formacao_escolaridade_titulacao_valida',
            )
        ]

    def __str__(self) -> str:
        """
        Retorna a representação textual da formação acadêmica
        """

        escolaridade = self.get_escolaridade_display()
        if self.titulacao:
            titulacao = self.get_titulacao_display()
            return f'{self.pessoa.nome} - {escolaridade} - {titulacao}'
        return f'{self.pessoa.nome} - {escolaridade}'


class SexoEnum(models.TextChoices):
    """
    Enumeração para representar o sexo de uma pessoa.
    """

    MASCULINO = 'M', 'Masculino'
    FEMININO = 'F', 'Feminino'
    OUTRO = 'O', 'Outro'


class Usuario(EntidadeBase):
    """
    Modelo que representa um usuário do sistema.
    """

    pessoa = models.OneToOneField(
        'Pessoa',
        on_delete=models.CASCADE,
        related_name='usuario',
    )

    # Permite que cada perfil no sistema tenha uma conta de autenticação
    # associada
    conta = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='perfil_usuario',
    )


class Pessoa(EntidadeBase):
    """
    Modelo que representa uma pessoa.
    """

    nome = models.CharField(max_length=255)
    cpf = models.CharField(
        max_length=11,
        unique=True,
        validators=[validar_cpf],
    )
    data_nascimento = models.DateField(validators=[validar_data_nascimento])
    sexo = models.CharField(
        max_length=1, choices=SexoEnum.choices, default=SexoEnum.OUTRO
    )

    def __str__(self):
        """Representação textual da pessoa."""
        return self.nome
