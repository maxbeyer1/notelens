"""
Apple Notes parser implementation using the Python apple-notes-parser library.
"""
import logging
from typing import Dict, Optional, Callable

from ...core.config import config
from .exceptions import DatabaseAccessError, ParserExecutionError
from .adapter import ParserAdapter

logger = logging.getLogger(__name__)


class NotesParser:
    """
    Handles parsing of Apple Notes database using the Python apple-notes-parser library.
    """
    # Constants
    MAX_RETRIES = 3

    def __init__(self):
        """
        Initialize the parser with configuration from the global config.
        """
        # Verify database exists
        self._verify_database_access()
        
        # Initialize the adapter
        self.adapter = ParserAdapter()

    def _verify_database_access(self) -> None:
        """Verify that the Apple Notes database exists and is accessible."""
        db_path = config.apple_notes.db_path
        if not db_path.exists():
            raise DatabaseAccessError(f"Apple Notes database not found at: {db_path}")
        
        logger.info("Apple Notes database found at: %s", db_path)

    def parse_database(self, retries: int = MAX_RETRIES, progress_callback: Optional[Callable[[float, str], None]] = None) -> Optional[Dict]:
        """
        Parse the Notes database using the Python apple-notes-parser library.

        Args:
            retries: Number of retries if parsing fails (default: MAX_RETRIES)
            progress_callback: Optional callback function to report parsing progress
                              The callback receives a float 0.0-1.0 indicating progress
                              and a string message describing the current operation

        Returns:
            Dict containing the parsed data or None if parsing fails

        Raises:
            DatabaseAccessError: If database access fails
            ParserExecutionError: If parser execution fails
        """
        logger.info("Starting Apple Notes database parsing")

        # Call progress callback with initial status
        if progress_callback:
            try:
                progress_callback(0.0, "Starting database parsing")
            except Exception as e:
                # Log but don't crash if the callback fails
                logger.warning("Progress callback failed (non-fatal): %s", str(e))

        # Attempt to parse the database with retries
        for attempt in range(retries):
            try:
                # Update progress for this attempt
                if progress_callback:
                    try:
                        progress_callback(0.1, f"Loading database data (attempt {attempt + 1}/{retries})")
                    except Exception as e:
                        logger.warning("Progress callback failed (non-fatal): %s", str(e))
                
                return self._execute_parser(progress_callback)
                
            except Exception as e:
                if attempt == retries - 1:
                    raise ParserExecutionError(f"Failed to parse database after {retries} attempts: {str(e)}") from e
                logger.warning("Parser attempt %d failed: %s", attempt + 1, e)
                continue

        return None

    def _execute_parser(self, progress_callback: Optional[Callable[[float, str], None]] = None) -> Dict:
        """Execute the Python parser and process output."""
        try:
            # Update progress callback
            if progress_callback:
                try:
                    progress_callback(0.2, "Initializing Apple Notes parser")
                except Exception as e:
                    logger.warning("Progress callback failed (non-fatal): %s", str(e))

            # Load and convert data using the adapter
            if progress_callback:
                try:
                    progress_callback(0.5, "Loading notes data")
                except Exception as e:
                    logger.warning("Progress callback failed (non-fatal): %s", str(e))
            
            data = self.adapter.load_and_convert_data()
            
            # Update progress callback
            if progress_callback:
                try:
                    progress_callback(0.8, "Validating data structure")
                except Exception as e:
                    logger.warning("Progress callback failed (non-fatal): %s", str(e))

            # Validate basic structure
            if not self._validate_data_structure(data):
                raise ParserExecutionError("Invalid data structure in parser output")

            # Update progress callback - completed
            if progress_callback:
                try:
                    progress_callback(1.0, "Parsing completed successfully")
                except Exception as e:
                    logger.warning("Progress callback failed (non-fatal): %s", str(e))

            return data

        except Exception as e:
            logger.error("Parser execution failed: %s", str(e))
            raise ParserExecutionError(f"Unexpected error during parsing: {str(e)}") from e

    def _validate_data_structure(self, data: Dict) -> bool:
        """
        Validate the basic structure of the parser output.

        Args:
            data: Dictionary containing parsed data

        Returns:
            bool indicating if the structure is valid
        """
        required_keys = {'version', 'notes', 'folders', 'accounts'}
        if not all(key in data for key in required_keys):
            logger.error("Missing required keys in parser output")
            return False

        # Validate notes structure
        for note_id, note in data.get('notes', {}).items():
            if not isinstance(note, dict):
                logger.error("Invalid note structure for note_id: %s", note_id)
                return False

            required_note_keys = {
                'title', 'creation_time', 'modify_time',
                'folder_key', 'account_key', 'uuid'
            }
            if not all(key in note for key in required_note_keys):
                logger.error("Missing required keys in note: %s", note_id)
                return False

        logger.info("Data structure validation successful")
        return True