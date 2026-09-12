from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('portfolios', '0003_notification'),
    ]

    operations = [
        migrations.AlterField(
            model_name='decision',
            name='action',
            field=models.CharField(choices=[('accept', 'accepted'), ('reject', 'rejected'), ('defer', 'deferred'), ('restore', 'restored')], max_length=12),
        ),
        migrations.AlterField(
            model_name='notification',
            name='kind',
            field=models.CharField(choices=[('new_signal', 'New filing signal'), ('proposal_ready', 'Proposal computed'), ('proposal_stale', 'Proposal is stale'), ('limit_breach', 'Share limit exceeded')], max_length=20),
        ),
        migrations.AlterField(
            model_name='portfolio',
            name='kind',
            field=models.CharField(choices=[('demo', 'demo'), ('model', 'model'), ('imported', 'imported')], default='demo', max_length=12),
        ),
        migrations.AlterField(
            model_name='proposalversion',
            name='status',
            field=models.CharField(choices=[('queued', 'queued'), ('running', 'running'), ('ready', 'ready'), ('failed', 'failed'), ('stale', 'stale')], default='queued', max_length=12),
        ),
        migrations.AlterField(
            model_name='transaction',
            name='kind',
            field=models.CharField(choices=[('buy', 'Buy'), ('sell', 'Sell'), ('dividend', 'Dividend'), ('deposit', 'Deposit'), ('withdrawal', 'Withdrawal'), ('fee', 'Fee')], max_length=12),
        ),
    ]
