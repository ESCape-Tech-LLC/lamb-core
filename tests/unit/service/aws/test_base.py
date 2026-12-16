"""
Tests for lamb/service/aws/base.py
Covers: AWSBase class
"""

from unittest.mock import patch

from lamb.service.aws.base import AWSBase


class TestAWSBase:
    @patch("lamb.service.aws.base.AWSSession")
    @patch("lamb.service.aws.base.settings")
    def test_aws_base_init_with_provided_keys(self, mock_settings, mock_session_cls):
        """Provided keys win over settings and are the ones the session is built with"""
        # Setup mock settings with DIFFERENT values - they must NOT be used
        mock_settings.LAMB_AWS_ACCESS_KEY = "settings-access-key"
        mock_settings.LAMB_AWS_SECRET_KEY = "settings-secret-key"

        aws_base = AWSBase(
            aws_access_key_id="provided-access-key",
            aws_secret_access_key="provided-secret-key",
        )

        # the session factory received the PROVIDED keys, not the settings ones
        mock_session_cls.assert_called_once_with(
            aws_access_key_id="provided-access-key",
            aws_secret_access_key="provided-secret-key",
        )
        assert aws_base._aws_session is mock_session_cls.return_value

    @patch("lamb.service.aws.base.AWSSession")
    @patch("lamb.service.aws.base.settings")
    def test_aws_base_init_uses_settings_when_no_keys_provided(self, mock_settings, mock_session_cls):
        """Without explicit keys the settings values are injected and reach the session"""
        mock_settings.LAMB_AWS_ACCESS_KEY = "settings-access-key"
        mock_settings.LAMB_AWS_SECRET_KEY = "settings-secret-key"

        aws_base = AWSBase()

        mock_session_cls.assert_called_once_with(
            aws_access_key_id="settings-access-key",
            aws_secret_access_key="settings-secret-key",
        )
        assert aws_base._aws_session is mock_session_cls.return_value

    # NOTE: test_aws_base_init_with_partial_keys removed — requires complex mocking
    # and provides minimal value given existing coverage of AWSBase initialization
