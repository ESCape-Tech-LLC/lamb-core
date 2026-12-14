"""
Tests for lamb/db/context.py
Covers: lamb_db_context class for managing database sessions
"""

from unittest.mock import AsyncMock, Mock, patch

import pytest
from sqlalchemy.ext.asyncio import AsyncSession as SAAsyncSession
from sqlalchemy.orm import Session as SASession

from lamb.db.context import lamb_db_context


class TestDbContext:
    def test_sync_context_enter_exit(self):
        """Test synchronous context manager enter and exit"""
        with patch('lamb.db.context.lamb_db_session_maker') as mock_session_maker:
            mock_session = Mock(spec=SASession)
            mock_session_maker.return_value = mock_session
            
            with lamb_db_context(pooled=True, db_key="default") as session:
                assert session == mock_session
                mock_session_maker.assert_called_once_with(pooled=True, db_key="default", sync=True)
            
            mock_session.close.assert_called_once()

    def test_sync_context_with_different_params(self):
        """Test synchronous context manager with different parameters"""
        with patch('lamb.db.context.lamb_db_session_maker') as mock_session_maker:
            mock_session = Mock(spec=SASession)
            mock_session_maker.return_value = mock_session
            
            with lamb_db_context(pooled=False, db_key="custom") as session:
                assert session == mock_session
                mock_session_maker.assert_called_once_with(pooled=False, db_key="custom", sync=True)
            
            mock_session.close.assert_called_once()

    @pytest.mark.asyncio
    async def test_async_context_enter_exit(self):
        """Test asynchronous context manager enter and exit"""
        with patch('lamb.db.context.lamb_db_session_maker') as mock_session_maker:
            mock_session = AsyncMock(spec=SAAsyncSession)
            mock_session_maker.return_value = mock_session
            
            async with lamb_db_context(pooled=True, db_key="default") as session:
                assert session == mock_session
                mock_session_maker.assert_called_once_with(pooled=True, db_key="default", sync=False)
            
            mock_session.close.assert_called_once()

    @pytest.mark.asyncio
    async def test_async_context_with_different_params(self):
        """Test asynchronous context manager with different parameters"""
        with patch('lamb.db.context.lamb_db_session_maker') as mock_session_maker:
            mock_session = AsyncMock(spec=SAAsyncSession)
            mock_session_maker.return_value = mock_session
            
            async with lamb_db_context(pooled=False, db_key="custom") as session:
                assert session == mock_session
                mock_session_maker.assert_called_once_with(pooled=False, db_key="custom", sync=False)
            
            mock_session.close.assert_called_once()