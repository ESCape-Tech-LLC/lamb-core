"""
Tests for lamb/db/session.py
Covers: engine creation, session makers, declarative base creation
"""

from unittest.mock import AsyncMock, Mock, patch

import pytest
from sqlalchemy.ext.asyncio import AsyncSession as SAAsyncSession
from sqlalchemy.orm import Session as SASession

from lamb.db.session import (
    _engines_registry,
    get_engine,
    lamb_db_session_maker,
)
from lamb.exc import ServerError


class TestDbSession:
    @pytest.fixture(autouse=True)
    def clean_engines_registry(self):
        """Prevent global engine-registry leaks between tests.

        ``get_engine`` caches engines in the module-level ``_engines_registry``
        (lamb/db/session.py); tests that mock ``create_engine`` store Mock
        engines there. Without cleanup a Mock engine leaks into the registry
        and later tests (e.g. integration tests whose DB middleware resolves
        a real session) fail with opaque errors such as
        "TypeError: 'Mock' object is not iterable".
        """
        yield
        _engines_registry.clear()

    def test_lamb_db_session_maker_sync(self):
        """Test lamb_db_session_maker for synchronous session"""
        with patch("lamb.db.session.get_session_maker") as mock_get_session_maker:
            mock_maker = Mock()
            mock_session = Mock(spec=SASession)
            mock_maker.return_value = mock_session
            mock_get_session_maker.return_value = mock_maker

            result = lamb_db_session_maker(pooled=True, db_key="default", sync=True)

            assert result == mock_session
            mock_get_session_maker.assert_called_once_with(db_key="default", pooled=True, sync=True)
            mock_maker.assert_called_once()

    @pytest.mark.asyncio
    async def test_lamb_db_session_maker_async(self):
        """Test lamb_db_session_maker for asynchronous session"""
        with patch("lamb.db.session.get_session_maker") as mock_get_session_maker:
            mock_maker = Mock()
            mock_session = AsyncMock(spec=SAAsyncSession)
            mock_maker.return_value = mock_session
            mock_get_session_maker.return_value = mock_maker

            result = lamb_db_session_maker(pooled=True, db_key="default", sync=False)

            assert result == mock_session
            mock_get_session_maker.assert_called_once_with(db_key="default", pooled=True, sync=False)
            mock_maker.assert_called_once()

    def test_get_engine_existing(self):
        """Test get_engine with existing engine in registry"""
        mock_engine = Mock()
        _engines_registry[("default", True, True)] = mock_engine

        result = get_engine("default", pooled=True, sync=True)

        assert result == mock_engine
        _engines_registry.clear()

    def test_get_engine_new(self):
        """Test get_engine creates new engine with proper parameters"""
        with patch("lamb.db.session._configs_registry") as mock_configs_registry:
            mock_config = Mock()
            mock_config.connection_string_.return_value = "postgresql://user:pass@localhost/testdb"
            mock_config.engine_options_.return_value = {"pool_size": 10}
            mock_configs_registry.__getitem__.return_value = mock_config
            mock_configs_registry.__contains__.return_value = True

            with patch("lamb.db.session.create_engine") as mock_create_engine:
                mock_engine = Mock()
                mock_create_engine.return_value = mock_engine

                result = get_engine("default", pooled=True, sync=True)

                assert result == mock_engine
                # Check that create_engine was called with correct parameters
                mock_create_engine.assert_called_once_with(url="postgresql://user:pass@localhost/testdb", pool_size=10)
                assert _engines_registry[("default", True, True)] == mock_engine
                _engines_registry.clear()

    def test_get_engine_missing_config(self):
        """Test get_engine raises ServerError when db_key is not found"""
        # Clear registry to ensure clean state
        _engines_registry.clear()

        with patch("lamb.db.session._configs_registry") as mock_configs_registry:
            mock_configs_registry.__contains__.return_value = False

            with pytest.raises(ServerError, match="Database session constructor failed"):
                get_engine("nonexistent", pooled=True, sync=True)

    def test_engine_creation_parameters(self):
        """Test that engines are created with correct parameters for different scenarios"""
        # Reset registry
        _engines_registry.clear()

        with patch("lamb.db.session._configs_registry") as mock_configs_registry:
            mock_config = Mock()
            mock_config.connection_string_.return_value = "postgresql://user:pass@localhost/testdb"
            mock_config.engine_options_.return_value = {"pool_size": 5}
            mock_configs_registry.__getitem__.return_value = mock_config
            mock_configs_registry.__contains__.return_value = True

            with patch("lamb.db.session.create_engine") as mock_create_engine:
                mock_engine = Mock()
                mock_create_engine.return_value = mock_engine

                get_engine("default", pooled=True, sync=True)

                # Verify create_engine was called with correct parameters
                mock_create_engine.assert_called_once_with(url="postgresql://user:pass@localhost/testdb", pool_size=5)
