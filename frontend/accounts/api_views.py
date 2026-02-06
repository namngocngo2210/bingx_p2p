from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
import json
import os

from .models import Account, Platform
from .serializers import (
    AccountSerializer, AccountCreateUpdateSerializer,
    PlatformSerializer, SystemConfigSerializer
)
from transactions.models import SystemConfig


class PlatformViewSet(viewsets.ReadOnlyModelViewSet):
    """API endpoint for platforms (read-only)"""
    queryset = Platform.objects.filter(status='active')
    serializer_class = PlatformSerializer


class AccountViewSet(viewsets.ModelViewSet):
    """API endpoint for user accounts"""
    serializer_class = AccountSerializer
    
    def get_queryset(self):
        return Account.objects.filter(user=self.request.user).select_related('platform')
    
    def get_serializer_class(self):
        if self.action in ['create', 'update', 'partial_update']:
            return AccountCreateUpdateSerializer
        return AccountSerializer
    
    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class SystemConfigViewSet(viewsets.ModelViewSet):
    """API endpoint for system config"""
    serializer_class = SystemConfigSerializer
    
    def get_queryset(self):
        return SystemConfig.objects.filter(user=self.request.user)
    
    def get_object(self):
        # Auto-create config if not exists
        obj, _ = SystemConfig.objects.get_or_create(user=self.request.user)
        return obj
    
    def list(self, request, *args, **kwargs):
        # Return single config instead of list
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return Response(serializer.data)


# ========== CONFIG JSON API (giữ nguyên logic cũ) ==========
CONFIG_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 
    'backend', 'config.json'
)


class ConfigJsonAPIView(APIView):
    """API to read/write backend config.json"""
    
    def get(self, request):
        """Read config.json"""
        try:
            with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
                config = json.load(f)
            return Response({'success': True, 'config': config})
        except FileNotFoundError:
            return Response({'error': 'Config file not found'}, status=status.HTTP_404_NOT_FOUND)
        except json.JSONDecodeError as e:
            return Response({'error': f'Invalid JSON: {str(e)}'}, status=status.HTTP_400_BAD_REQUEST)
    
    def post(self, request):
        """Save config.json"""
        try:
            config = request.data.get('config')
            if not config:
                return Response({'error': 'Missing config data'}, status=status.HTTP_400_BAD_REQUEST)
            
            # Backup old config
            backup_path = CONFIG_PATH + '.bak'
            if os.path.exists(CONFIG_PATH):
                with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
                    old_config = f.read()
                with open(backup_path, 'w', encoding='utf-8') as f:
                    f.write(old_config)
            
            # Save new config
            with open(CONFIG_PATH, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=4, ensure_ascii=False)
            
            return Response({'success': True, 'message': 'Config saved successfully'})
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
