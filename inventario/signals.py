from django.contrib.auth import get_user_model
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Perfil


@receiver(post_save, sender=get_user_model())
def criar_perfil(sender, instance, created, **kwargs):
    """Todo usuário novo ganha um perfil: superusuário vira administrador; os demais, usuário comum."""
    if created:
        Perfil.objects.get_or_create(
            user=instance,
            defaults={"papel": Perfil.Papel.ADMIN if instance.is_superuser else Perfil.Papel.USUARIO},
        )
