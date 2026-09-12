from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('market', '0003_corporateevent'),
    ]

    operations = [
        migrations.AlterField(
            model_name='corporateevent',
            name='kind',
            field=models.CharField(choices=[('earnings', 'Earnings report'), ('dividend', 'Dividend'), ('macro', 'Macro event')], db_index=True, max_length=12),
        ),
    ]
