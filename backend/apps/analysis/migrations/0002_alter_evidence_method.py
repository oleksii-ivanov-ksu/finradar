from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('analysis', '0001_initial'),
    ]

    operations = [
        migrations.AlterField(
            model_name='evidence',
            name='method',
            field=models.CharField(choices=[('exact', 'Exact'), ('fuzzy', 'Fuzzy'), ('none', 'Not found'), ('empty', 'Empty'), ('unverified', 'Not verified (document unavailable)'), ('corpus', 'Verified by the research pipeline')], max_length=16),
        ),
    ]
