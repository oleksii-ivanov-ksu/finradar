import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('market', '0005_analystconsensus'),
    ]

    operations = [
        migrations.CreateModel(
            name='ExchangeStatus',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('exchange', models.CharField(max_length=16, unique=True)),
                ('name', models.CharField(blank=True, max_length=120)),
                ('timezone', models.CharField(default='America/New_York', max_length=48)),
                ('is_open', models.BooleanField(default=False)),
                ('opening_hour', models.CharField(blank=True, max_length=32)),
                ('closing_hour', models.CharField(blank=True, max_length=32)),
                ('fetched_at', models.DateTimeField()),
            ],
            options={
                'ordering': ['exchange'],
            },
        ),
        migrations.CreateModel(
            name='MarketRiskPremium',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('country', models.CharField(max_length=64, unique=True)),
                ('continent', models.CharField(blank=True, max_length=32)),
                ('country_risk_premium', models.FloatField(blank=True, null=True)),
                ('total_equity_risk_premium', models.FloatField(blank=True, null=True)),
                ('retrieved_at', models.DateTimeField()),
            ],
            options={
                'abstract': False,
            },
        ),
        migrations.CreateModel(
            name='TreasuryRate',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('date', models.DateField(unique=True)),
                ('month1', models.FloatField(blank=True, null=True)),
                ('month2', models.FloatField(blank=True, null=True)),
                ('month3', models.FloatField(blank=True, null=True)),
                ('month6', models.FloatField(blank=True, null=True)),
                ('year1', models.FloatField(blank=True, null=True)),
                ('year2', models.FloatField(blank=True, null=True)),
                ('year3', models.FloatField(blank=True, null=True)),
                ('year5', models.FloatField(blank=True, null=True)),
                ('year7', models.FloatField(blank=True, null=True)),
                ('year10', models.FloatField(blank=True, null=True)),
                ('year20', models.FloatField(blank=True, null=True)),
                ('year30', models.FloatField(blank=True, null=True)),
                ('retrieved_at', models.DateTimeField()),
            ],
            options={
                'ordering': ['-date'],
            },
        ),
        migrations.AlterField(
            model_name='corporateevent',
            name='kind',
            field=models.CharField(choices=[('earnings', 'Earnings report'), ('dividend', 'Dividend'), ('split', 'Stock split'), ('filing_8k', 'Material event (8-K)'), ('macro', 'Macro event')], db_index=True, max_length=12),
        ),
        migrations.CreateModel(
            name='EconomicIndicator',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('name', models.CharField(db_index=True, max_length=48)),
                ('date', models.DateField()),
                ('value', models.FloatField()),
                ('retrieved_at', models.DateTimeField()),
            ],
            options={
                'ordering': ['name', '-date'],
                'unique_together': {('name', 'date')},
            },
        ),
        migrations.CreateModel(
            name='ExchangeHoliday',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('exchange', models.CharField(db_index=True, max_length=16)),
                ('date', models.DateField(db_index=True)),
                ('name', models.CharField(blank=True, max_length=120)),
                ('is_closed', models.BooleanField(default=True)),
                ('adj_open_time', models.CharField(blank=True, max_length=8)),
                ('adj_close_time', models.CharField(blank=True, max_length=8)),
                ('retrieved_at', models.DateTimeField()),
            ],
            options={
                'ordering': ['exchange', 'date'],
                'unique_together': {('exchange', 'date')},
            },
        ),
        migrations.CreateModel(
            name='IndexMembershipChange',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('index', models.CharField(db_index=True, default='SP500', max_length=16)),
                ('date', models.DateField(db_index=True)),
                ('symbol', models.CharField(blank=True, max_length=12)),
                ('added_security', models.CharField(blank=True, max_length=200)),
                ('removed_ticker', models.CharField(blank=True, max_length=12)),
                ('removed_security', models.CharField(blank=True, max_length=200)),
                ('reason', models.TextField(blank=True)),
                ('retrieved_at', models.DateTimeField()),
            ],
            options={
                'ordering': ['-date'],
                'unique_together': {('index', 'date', 'symbol', 'removed_ticker')},
            },
        ),
        migrations.CreateModel(
            name='InstrumentQuote',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('price', models.DecimalField(blank=True, decimal_places=4, max_digits=16, null=True)),
                ('change', models.DecimalField(blank=True, decimal_places=4, max_digits=16, null=True)),
                ('change_pct', models.FloatField(blank=True, null=True)),
                ('volume', models.BigIntegerField(blank=True, null=True)),
                ('day_low', models.DecimalField(blank=True, decimal_places=4, max_digits=16, null=True)),
                ('day_high', models.DecimalField(blank=True, decimal_places=4, max_digits=16, null=True)),
                ('year_low', models.DecimalField(blank=True, decimal_places=4, max_digits=16, null=True)),
                ('year_high', models.DecimalField(blank=True, decimal_places=4, max_digits=16, null=True)),
                ('price_avg_50', models.DecimalField(blank=True, decimal_places=4, max_digits=16, null=True)),
                ('price_avg_200', models.DecimalField(blank=True, decimal_places=4, max_digits=16, null=True)),
                ('open', models.DecimalField(blank=True, decimal_places=4, max_digits=16, null=True)),
                ('previous_close', models.DecimalField(blank=True, decimal_places=4, max_digits=16, null=True)),
                ('market_cap', models.BigIntegerField(blank=True, null=True)),
                ('quote_at', models.DateTimeField(blank=True, null=True)),
                ('retrieved_at', models.DateTimeField()),
                ('instrument', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='quote', to='market.instrument')),
            ],
            options={
                'abstract': False,
            },
        ),
        migrations.CreateModel(
            name='SectorSnapshot',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('date', models.DateField(db_index=True)),
                ('exchange', models.CharField(default='NASDAQ', max_length=16)),
                ('level', models.CharField(choices=[('sector', 'Sector'), ('industry', 'Industry')], default='sector', max_length=8)),
                ('name', models.CharField(max_length=120)),
                ('average_change', models.FloatField(blank=True, null=True)),
                ('pe', models.FloatField(blank=True, null=True)),
                ('retrieved_at', models.DateTimeField()),
            ],
            options={
                'ordering': ['-date', 'name'],
                'unique_together': {('date', 'exchange', 'level', 'name')},
            },
        ),
        migrations.CreateModel(
            name='BenchmarkSectorWeight',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('sector', models.CharField(max_length=64)),
                ('weight_pct', models.FloatField()),
                ('retrieved_at', models.DateTimeField()),
                ('instrument', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='benchmark_sector_weights', to='market.instrument')),
            ],
            options={
                'ordering': ['instrument', '-weight_pct'],
                'unique_together': {('instrument', 'sector')},
            },
        ),
    ]
