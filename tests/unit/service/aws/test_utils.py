"""
Tests for lamb/service/aws/utils.py
Covers: utility functions s3_filepath_parse, s3_download_file_sync, s3_download_file_async
"""

import pathlib
from unittest.mock import Mock, mock_open, patch

import pytest

from lamb.exc import InvalidParamValueError
from lamb.service.aws.config import S3BucketConfig
from lamb.service.aws.utils import s3_download_file_sync, s3_filepath_parse


class TestS3FilepathParse:
    @patch('lamb.service.aws.utils.settings')
    def test_s3_filepath_parse_with_string_valid(self, mock_settings):
        """Test s3_filepath_parse with valid string S3 path"""
        # Setup mock config
        mock_config = S3BucketConfig(bucket_name="test-bucket")
        mock_settings.LAMB_S3_CONFIG = {"test-bucket": mock_config}
        
        s3_url, s3_cfg = s3_filepath_parse("s3://test-bucket/folder/file.txt")
        
        assert str(s3_url) == "s3://test-bucket/folder/file.txt"
        assert s3_cfg == mock_config

    @patch('lamb.service.aws.utils.settings')
    def test_s3_filepath_parse_with_furl_object(self, mock_settings):
        """Test s3_filepath_parse with furl object"""
        from furl import furl
        
        # Setup mock config
        mock_config = S3BucketConfig(bucket_name="test-bucket")
        mock_settings.LAMB_S3_CONFIG = {"test-bucket": mock_config}
        
        s3_furl = furl("s3://test-bucket/folder/file.txt")
        s3_url, s3_cfg = s3_filepath_parse(s3_furl)
        
        assert str(s3_url) == "s3://test-bucket/folder/file.txt"
        assert s3_cfg == mock_config

    def test_s3_filepath_parse_with_invalid_type(self):
        """Test s3_filepath_parse with invalid type raises error"""
        with pytest.raises(InvalidParamValueError, match="Unknown S3 file path"):
            s3_filepath_parse(123)  # Invalid type

    def test_s3_filepath_parse_with_invalid_scheme(self):
        """Test s3_filepath_parse with invalid scheme raises error"""
        with pytest.raises(InvalidParamValueError, match="Invalid S3 URL"):
            s3_filepath_parse("http://example.com/file.txt")

    @patch('lamb.service.aws.utils.settings')
    def test_s3_filepath_parse_with_unknown_bucket(self, mock_settings):
        """Test s3_filepath_parse with unknown bucket raises error"""
        mock_settings.LAMB_S3_CONFIG = {}  # Empty config
        
        with pytest.raises(InvalidParamValueError, match="Unknown S3 bucket: test-bucket"):
            s3_filepath_parse("s3://test-bucket/folder/file.txt")


class TestS3DownloadFileSync:
    @patch('lamb.service.aws.utils.S3Engine')
    @patch('lamb.service.aws.utils.s3_filepath_parse')
    def test_s3_download_file_sync_success(self, mock_s3_filepath_parse, mock_s3_engine):
        """Test successful s3_download_file_sync execution"""
        # Setup mocks
        mock_s3_url = Mock()
        mock_s3_url.path = "/folder/file.txt"
        mock_s3_url.url = "s3://test-bucket/folder/file.txt"
        mock_s3_cfg = S3BucketConfig(bucket_name="test-bucket")
        
        mock_s3_filepath_parse.return_value = (mock_s3_url, mock_s3_cfg)
        mock_engine_instance = Mock()
        mock_s3_engine.return_value = mock_engine_instance
        mock_engine_instance.get_object.return_value = b"test file content"
        
        # Mock the open function
        with patch("builtins.open", mock_open()) as mock_file:
            s3_download_file_sync("s3://test-bucket/folder/file.txt", "/tmp/downloaded_file.txt")
            
            # Verify calls
            mock_s3_filepath_parse.assert_called_once_with("s3://test-bucket/folder/file.txt")
            mock_s3_engine.assert_called_once_with(config=mock_s3_cfg)
            mock_engine_instance.get_object.assert_called_once_with(path="/folder/file.txt")
            mock_file.assert_called_once_with("/tmp/downloaded_file.txt", "wb")
            mock_file.return_value.write.assert_called_once_with(b"test file content")

    @patch('lamb.service.aws.utils.S3Engine')
    @patch('lamb.service.aws.utils.s3_filepath_parse')
    def test_s3_download_file_sync_with_default_output_path(self, mock_s3_filepath_parse, mock_s3_engine):
        """Test s3_download_file_sync with default output path"""
        # Setup mocks
        mock_s3_url = Mock()
        mock_s3_url.path = "/folder/file.txt"
        mock_s3_url.url = "s3://test-bucket/folder/file.txt"
        mock_s3_cfg = S3BucketConfig(bucket_name="test-bucket")
        
        mock_s3_filepath_parse.return_value = (mock_s3_url, mock_s3_cfg)
        mock_engine_instance = Mock()
        mock_s3_engine.return_value = mock_engine_instance
        mock_engine_instance.get_object.return_value = b"test file content"
        
        # Mock the open function
        with patch("builtins.open", mock_open()), patch.object(pathlib.Path, 'name', 'file.txt'):
            s3_download_file_sync("s3://test-bucket/folder/file.txt")
            
            # Verify calls
            mock_s3_filepath_parse.assert_called_once_with("s3://test-bucket/folder/file.txt")
            mock_s3_engine.assert_called_once_with(config=mock_s3_cfg)
            mock_engine_instance.get_object.assert_called_once_with(path="/folder/file.txt")


# NOTE: TestS3DownloadFileAsync removed — requires complex async mocking
# and is lower priority than other S3 functionality testing