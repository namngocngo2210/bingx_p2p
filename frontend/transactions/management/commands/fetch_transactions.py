from django.core.management.base import BaseCommand
from transactions.models import SystemConfig, Transaction
import requests
from datetime import datetime
from django.utils import timezone
import pytz
import time

class Command(BaseCommand):
    help = 'Fetches bank transactions from configured URLs'

    def add_arguments(self, parser):
        parser.add_argument(
            '--interval',
            type=int,
            help='Interval in seconds between fetches',
        )

    def handle(self, *args, **options):
        interval = options.get('interval')
        
        while True:
            self.stdout.write("Starting transaction fetch...")
            
            configs = SystemConfig.objects.exclude(url_transaction__isnull=True).exclude(url_transaction='')
            
            for config in configs:
                self.stdout.write(f"Fetching for user: {config.user.username} - URL: {config.url_transaction}")
                
                try:
                    response = requests.get(config.url_transaction, timeout=30)
                    data = response.json()
                    
                    if data.get('status') == 'success' and 'transactions' in data:
                        count = 0
                        for item in data['transactions']:
                            tid = str(item.get('transactionID'))
                            
                            # Check exist
                            if Transaction.objects.filter(transaction_id=tid).exists():
                                continue
                                
                            # Parse Date (e.g., 01/02/2024)
                            date_str = item.get('transactionDate')
                            try:
                                # Assuming UTC or local? Usually bank APIs are local time. 
                                # Let's assume Asia/Ho_Chi_Minh or naive first, then make aware.
                                # Format DD/MM/YYYY
                                dt = datetime.strptime(date_str, "%d/%m/%Y")
                                # Add current time or preserve just date? The SQL is timestamp with timezone.
                                # If only date is provided, we default to midnight.
                                # Note: The JSON example has only date. But real bank APIs often give time or separate time.
                                # In the example description: "013124 22:29:46". Maybe parse from description?
                                # For now, use the `transactionDate` field.
                                dt = timezone.make_aware(dt)
                            except Exception as e:
                                self.stderr.write(f"Date parse error {date_str}: {e}")
                                dt = timezone.now()

                            Transaction.objects.create(
                                user=config.user,
                                transaction_id=tid,
                                amount=item.get('amount'),
                                transaction_type=item.get('type'),
                                content=item.get('description'),
                                transaction_date=dt,
                                is_processed=False
                            )
                            count += 1
                            
                        self.stdout.write(self.style.SUCCESS(f"Saved {count} new transactions for {config.user.username}"))
                    else:
                        self.stderr.write(f"Failed to fetch or invalid format: {data.get('message')}")
                        
                except Exception as e:
                    self.stderr.write(self.style.ERROR(f"Error fetching for {config.user.username}: {e}"))
                    
            self.stdout.write("Done.")
            
            if interval:
                time.sleep(interval)
            else:
                break
