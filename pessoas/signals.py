from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import Usuario


@receiver(post_delete, sender=Usuario)
def deletar_pessoa_ao_apagar_user(sender, instance, **kwargs):
    """
    Função que deleta uma pessoa ao apagar o user
    :sender: pessoa que gerou o sinal
    :instance: pessoa que vai ser apagada
    """
    if getattr(instance, 'pessoa', None):
        instance.pessoa.delete()
