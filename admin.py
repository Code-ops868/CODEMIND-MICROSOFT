from django.contrib import admin
from .models import PerfilUsuario, Cliente, Emprestimo, Parcela, Pagamento

admin.site.register(PerfilUsuario)
admin.site.register(Cliente)
admin.site.register(Emprestimo)
admin.site.register(Parcela)
admin.site.register(Pagamento)