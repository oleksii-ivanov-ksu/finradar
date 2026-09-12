import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('market', '0004_alter_corporateevent_kind'),
    ]

    operations = [
        migrations.CreateModel(
            name='AnalystConsensus',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('strong_buy', models.PositiveSmallIntegerField(default=0)),
                ('buy', models.PositiveSmallIntegerField(default=0)),
                ('hold', models.PositiveSmallIntegerField(default=0)),
                ('sell', models.PositiveSmallIntegerField(default=0)),
                ('strong_sell', models.PositiveSmallIntegerField(default=0)),
                ('consensus', models.CharField(blank=True, max_length=24)),
                ('target_high', models.FloatField(blank=True, null=True)),
                ('target_low', models.FloatField(blank=True, null=True)),
                ('target_consensus', models.FloatField(blank=True, null=True)),
                ('target_median', models.FloatField(blank=True, null=True)),
                ('target_last_quarter_avg', models.FloatField(blank=True, null=True)),
                ('target_last_quarter_count', models.PositiveSmallIntegerField(blank=True, null=True)),
                ('target_last_year_avg', models.FloatField(blank=True, null=True)),
                ('target_last_year_count', models.PositiveSmallIntegerField(blank=True, null=True)),
                ('recent_grades', models.JSONField(blank=True, default=list)),
                ('rating_history', models.JSONField(blank=True, default=list)),
                ('source', models.CharField(choices=[('fmp', 'Financial Modeling Prep'), ('research_corpus', 'Research corpus 2006-2025'), ('sec_edgar', 'SEC EDGAR'), ('manual', 'Manual')], default='fmp', max_length=16)),
                ('retrieved_at', models.DateTimeField()),
                ('instrument', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='analyst_consensus', to='market.instrument')),
            ],
            options={
                'abstract': False,
            },
        ),
    ]
