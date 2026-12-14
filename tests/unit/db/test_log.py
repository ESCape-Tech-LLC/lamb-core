"""
Tests for lamb/db/log.py
Covers: SQL logging enable/disable functionality
"""

from unittest.mock import patch

from lamb.db.log import sql_logging_disable, sql_logging_enable


class TestDbLog:
    def test_sql_logging_enable(self):
        """Test sql_logging_enable function"""
        with patch('lamb.db.log.event') as mock_event:
            # Make sure contains returns False so listen is called
            mock_event.contains.return_value = False
            
            sql_logging_enable()
            
            # Should attach both listeners
            assert mock_event.listen.call_count == 2

    def test_sql_logging_disable(self):
        """Test sql_logging_disable function"""
        with patch('lamb.db.log.event') as mock_event:
            # Make sure contains returns True so remove is called
            mock_event.contains.return_value = True
            
            sql_logging_disable()
            
            # Should remove both listeners
            assert mock_event.remove.call_count == 2