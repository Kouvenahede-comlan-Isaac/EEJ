from django.contrib import admin
from django import forms
from django.http import HttpResponse
import csv
from datetime import datetime
from .models import NewsItem, Center, ContactMessage, Category, NewsMedia, ImpactMetrics


class NewsItemAdminForm(forms.ModelForm):
    class Meta:
        model = NewsItem
        fields = '__all__'
        help_texts = {
            'image': "Image de couverture affichée en premier dans les listes et en tête du carrousel. Ajoutez d'autres images/vidéos dans la section \"Médias\" ci-dessous.",
        }
        labels = {
            'image': 'Image de couverture',
        }
from django.utils import timezone


class RecentDateFilter(admin.SimpleListFilter):
    title = 'Période'
    parameter_name = 'periode'

    def lookups(self, request, model_admin):
        return [
            ('1d', 'Dernières 24h'),
            ('7d', '7 derniers jours'),
            ('30d', '30 derniers jours'),
        ]

    def queryset(self, request, queryset):
        value = self.value()
        if not value:
            return queryset
        now = timezone.now()
        if value == '1d':
            return queryset.filter(created__gte=now - timezone.timedelta(days=1))
        if value == '7d':
            return queryset.filter(created__gte=now - timezone.timedelta(days=7))
        if value == '30d':
            return queryset.filter(created__gte=now - timezone.timedelta(days=30))
        return queryset


@admin.register(NewsItem)
class NewsItemAdmin(admin.ModelAdmin):
    form = NewsItemAdminForm
    list_display = ('title', 'type', 'status', 'created', 'event_range')
    list_filter = ('type', 'status', 'created', 'event_start', 'event_end', 'category')
    search_fields = ('title', 'content', 'location')
    prepopulated_fields = {'slug': ('title',)}
    date_hierarchy = 'created'
    ordering = ('-created',)
    fieldsets = (
        (None, {'fields': ('title', 'slug', 'type', 'status', 'category')}),
        ('Contenu', {
            'fields': ('content', 'image'),
            'description': "Téléversez ici l'image de couverture. Pour plusieurs images ou des vidéos, utilisez le bloc \"Médias\" ci-dessous (ordre configurable)."
        }),
        ('Événement', {'fields': ('event_start', 'event_end', 'location')}),
        ('Meta', {'fields': ('created', 'updated')}),
    )
    readonly_fields = ('created', 'updated')

    class MediaInline(admin.TabularInline):
        model = NewsMedia
        extra = 1
        fields = ('file', 'media_type', 'caption', 'order')
        ordering = ('order', 'id')
        verbose_name = 'Média'
        verbose_name_plural = 'Médias'

    inlines = [MediaInline]

    def get_changeform_initial_data(self, request):
        initial = super().get_changeform_initial_data(request)
        preset_type = request.GET.get('type')
        if preset_type in ('post', 'event'):
            initial['type'] = preset_type
        return initial

    def event_range(self, obj: NewsItem):
        # Affichage lisible de l'intervalle
        if obj.type != 'event':
            return '—'
        from django.utils import formats
        start = obj.event_start or obj.date_event
        end = obj.event_end
        if start and end:
            return f"{formats.date_format(start, 'DATETIME_FORMAT')} → {formats.date_format(end, 'DATETIME_FORMAT')}"
        if start:
            return formats.date_format(start, 'DATETIME_FORMAT')
        return '—'
    event_range.short_description = "Période"

class CenterAdmin(admin.ModelAdmin):
    list_display = ('name', 'city', 'contact')


class ContactAdmin(admin.ModelAdmin):
    list_display = ('name', 'email', 'subject', 'created', 'handled')
    list_filter = ('handled', RecentDateFilter, 'created')
    search_fields = ('name', 'email', 'message')
    actions = ['exporter_messages_csv']

    def exporter_messages_csv(self, request, queryset):
        """Action admin: export des messages sélectionnés en CSV."""
        # Préparer réponse HTTP
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        response = HttpResponse(content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = f'attachment; filename="contact_messages_{timestamp}.csv"'
        writer = csv.writer(response, delimiter=';')
        # En-têtes
        writer.writerow([
            'ID', 'Nom', 'Email', 'Téléphone', 'Type de demande', 'Objet', 'Message', 'Créé le', 'Traité'
        ])
        for msg in queryset.select_related(None):
            writer.writerow([
                msg.id,
                msg.name,
                msg.email,
                msg.phone,
                msg.get_request_type_display(),
                msg.subject,
                msg.message.replace('\n', ' ').strip(),
                msg.created.strftime('%Y-%m-%d %H:%M:%S'),
                'oui' if msg.handled else 'non'
            ])
        return response
    exporter_messages_csv.short_description = 'Exporter en CSV les messages sélectionnés'


admin.site.register(Category)
admin.site.register(Center, CenterAdmin)
admin.site.register(ContactMessage, ContactAdmin)


@admin.register(ImpactMetrics)
class ImpactMetricsAdmin(admin.ModelAdmin):
    fieldsets = (
        (None, {
            'fields': ('jeunes_formes', 'sessions_sante', 'actions_environnement', 'zones_intervention'),
            'description': "Ces valeurs s'affichent sur les pages À propos et Soutenir. Vous pouvez saisir des formats comme 120+.",
        }),
    )

    def has_add_permission(self, request):
        # Option: limiter à un seul enregistrement
        if ImpactMetrics.objects.exists():
            return False
        return super().has_add_permission(request)
