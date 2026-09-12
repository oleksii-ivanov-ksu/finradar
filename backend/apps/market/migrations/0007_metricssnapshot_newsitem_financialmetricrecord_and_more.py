import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('market', '0006_exchangestatus_marketriskpremium_treasuryrate_and_more'),
    ]

    operations = [
        migrations.CreateModel(
            name='MetricsSnapshot',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('key_metrics_ttm', models.JSONField(blank=True, default=dict)),
                ('ratios_ttm', models.JSONField(blank=True, default=dict)),
                ('scores', models.JSONField(blank=True, default=dict)),
                ('dcf', models.JSONField(blank=True, default=dict)),
                ('rating', models.JSONField(blank=True, default=dict)),
                ('shares', models.JSONField(blank=True, default=dict)),
                ('employees', models.JSONField(blank=True, default=list)),
                ('sec_profile', models.JSONField(blank=True, default=dict)),
                ('peers', models.JSONField(blank=True, default=list)),
                ('pe_ttm', models.FloatField(blank=True, null=True)),
                ('dividend_yield_ttm', models.FloatField(blank=True, null=True)),
                ('roe_ttm', models.FloatField(blank=True, null=True)),
                ('net_margin_ttm', models.FloatField(blank=True, null=True)),
                ('retrieved_at', models.DateTimeField()),
                ('instrument', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='metrics_snapshot', to='market.instrument')),
            ],
            options={
                'abstract': False,
            },
        ),
        migrations.CreateModel(
            name='NewsItem',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('kind', models.CharField(choices=[('press', 'Press release'), ('news', 'News')], db_index=True, max_length=8)),
                ('published_at', models.DateTimeField(db_index=True)),
                ('publisher', models.CharField(blank=True, max_length=120)),
                ('site', models.CharField(blank=True, max_length=120)),
                ('title', models.CharField(max_length=400)),
                ('url', models.URLField(max_length=600, unique=True)),
                ('image', models.URLField(blank=True, max_length=600)),
                ('retrieved_at', models.DateTimeField()),
                ('instrument', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='news', to='market.instrument')),
            ],
            options={
                'ordering': ['-published_at'],
            },
        ),
        migrations.CreateModel(
            name='FinancialMetricRecord',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('period_end', models.DateField(blank=True, null=True)),
                ('published_at', models.DateTimeField(blank=True, null=True)),
                ('available_at', models.DateTimeField(blank=True, null=True)),
                ('retrieved_at', models.DateTimeField(blank=True, null=True)),
                ('kind', models.CharField(choices=[('key_metrics', 'Key metrics'), ('ratios', 'Ratios'), ('growth', 'Growth')], max_length=16)),
                ('period_type', models.CharField(default='quarter', max_length=8)),
                ('fiscal_year', models.PositiveSmallIntegerField(blank=True, null=True)),
                ('fiscal_period', models.CharField(blank=True, max_length=8)),
                ('values', models.JSONField(blank=True, default=dict)),
                ('instrument', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='metric_records', to='market.instrument')),
            ],
            options={
                'ordering': ['instrument', 'kind', '-period_end'],
                'unique_together': {('instrument', 'kind', 'period_type', 'period_end')},
            },
        ),
        migrations.CreateModel(
            name='InsiderStat',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('year', models.PositiveSmallIntegerField()),
                ('quarter', models.PositiveSmallIntegerField()),
                ('acquired_transactions', models.PositiveIntegerField(default=0)),
                ('disposed_transactions', models.PositiveIntegerField(default=0)),
                ('total_acquired', models.FloatField(default=0)),
                ('total_disposed', models.FloatField(default=0)),
                ('total_purchases', models.PositiveIntegerField(default=0)),
                ('total_sales', models.PositiveIntegerField(default=0)),
                ('retrieved_at', models.DateTimeField()),
                ('instrument', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='insider_stats', to='market.instrument')),
            ],
            options={
                'ordering': ['instrument', '-year', '-quarter'],
                'unique_together': {('instrument', 'year', 'quarter')},
            },
        ),
        migrations.CreateModel(
            name='InsiderTrade',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('filing_date', models.DateField(db_index=True)),
                ('transaction_date', models.DateField(blank=True, null=True)),
                ('reporting_name', models.CharField(blank=True, max_length=160)),
                ('type_of_owner', models.CharField(blank=True, max_length=160)),
                ('transaction_type', models.CharField(blank=True, max_length=64)),
                ('acquisition_or_disposition', models.CharField(blank=True, max_length=2)),
                ('direct_or_indirect', models.CharField(blank=True, max_length=2)),
                ('form_type', models.CharField(blank=True, max_length=8)),
                ('securities_transacted', models.FloatField(blank=True, null=True)),
                ('price', models.FloatField(blank=True, null=True)),
                ('securities_owned', models.FloatField(blank=True, null=True)),
                ('security_name', models.CharField(blank=True, max_length=120)),
                ('url', models.URLField(blank=True, max_length=400)),
                ('retrieved_at', models.DateTimeField()),
                ('instrument', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='insider_trades', to='market.instrument')),
            ],
            options={
                'ordering': ['-filing_date'],
                'unique_together': {('instrument', 'filing_date', 'reporting_name', 'transaction_type', 'securities_transacted', 'price')},
            },
        ),
        migrations.CreateModel(
            name='RevenueSegment',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('period_end', models.DateField(blank=True, null=True)),
                ('published_at', models.DateTimeField(blank=True, null=True)),
                ('available_at', models.DateTimeField(blank=True, null=True)),
                ('retrieved_at', models.DateTimeField(blank=True, null=True)),
                ('kind', models.CharField(choices=[('product', 'Product'), ('geographic', 'Geographic')], max_length=12)),
                ('period_type', models.CharField(default='annual', max_length=8)),
                ('fiscal_year', models.PositiveSmallIntegerField(blank=True, null=True)),
                ('fiscal_period', models.CharField(blank=True, max_length=8)),
                ('currency', models.CharField(default='USD', max_length=3)),
                ('data', models.JSONField(blank=True, default=dict)),
                ('instrument', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='revenue_segments', to='market.instrument')),
            ],
            options={
                'ordering': ['instrument', 'kind', '-period_end'],
                'unique_together': {('instrument', 'kind', 'period_type', 'period_end')},
            },
        ),
    ]
