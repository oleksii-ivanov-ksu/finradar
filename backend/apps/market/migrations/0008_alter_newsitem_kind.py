from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('market', '0007_metricssnapshot_newsitem_financialmetricrecord_and_more'),
    ]

    operations = [
        migrations.AlterField(
            model_name='newsitem',
            name='kind',
            field=models.CharField(choices=[('press', 'Press release'), ('news', 'News'), ('general', 'General market news')], db_index=True, max_length=8),
        ),
    ]
