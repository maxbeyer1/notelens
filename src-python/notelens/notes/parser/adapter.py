"""
Adapter layer to bridge apple-notes-parser models to current NoteLens format.

This module converts the Python apple-notes-parser library's data models
to the dictionary format expected by the existing NoteLens processing pipeline.
"""
from typing import Dict, List, Optional, Any
from datetime import datetime
import logging

from apple_notes_parser import AppleNotesParser
from apple_notes_parser.models import Note as AppleNote, Folder as AppleFolder, Account as AppleAccount

logger = logging.getLogger(__name__)


class ParserAdapter:
    """
    Adapter class to convert apple-notes-parser models to NoteLens format.
    
    This class handles the mapping between the Python library's data models
    and the dictionary structure expected by the existing NoteLens pipeline.
    """
    
    def __init__(self):
        """Initialize the adapter."""
        # Initialize with the database path from config
        from ...core.config import config
        db_path = str(config.apple_notes.db_path)
        self.parser = AppleNotesParser(database_path=db_path)
        self._folder_lookup = {}  # Cache for folder lookups
        self._account_lookup = {}  # Cache for account lookups
    
    def load_and_convert_data(self) -> Dict[str, Any]:
        """
        Load data from Apple Notes and convert to NoteLens format.
        
        Returns:
            Dictionary with structure: {'notes': {}, 'folders': {}, 'accounts': {}}
            compatible with existing NoteLens processing pipeline.
        """
        # Load data from the Python parser
        self.parser.load_data()
        
        # Build lookup tables for efficient conversion
        self._build_lookup_tables()
        
        # Convert data to expected format
        result = {
            'notes': self._convert_notes(),
            'folders': self._convert_folders(),
            'accounts': self._convert_accounts(),
            'version': getattr(self.parser, 'version', 'apple-notes-parser-python')
        }
        
        logger.info(
            "Converted %d notes, %d folders, %d accounts",
            len(result['notes']),
            len(result['folders']),
            len(result['accounts'])
        )
        
        return result
    
    def _build_lookup_tables(self):
        """Build lookup tables for folders and accounts."""
        # Build folder lookup: folder_id -> folder_data
        for folder in self.parser.folders:
            self._folder_lookup[folder.uuid] = {
                'id': getattr(folder, 'id', None),
                'name': folder.name,
                'uuid': folder.uuid,
                'parent_id': folder.parent_id,
                'account': folder.account
            }
        
        # Build account lookup: account_id -> account_data  
        for account in self.parser.accounts:
            self._account_lookup[account.identifier] = {
                'id': account.id,
                'name': account.name,
                'identifier': account.identifier,
                'user_record_name': account.user_record_name
            }
    
    def _convert_notes(self) -> Dict[str, Dict]:
        """Convert apple-notes-parser Note objects to NoteLens format."""
        converted_notes = {}
        
        for note in self.parser.notes:
            # Get folder and account information
            folder_data = self._get_folder_data(note.folder)
            account_data = self._get_account_data(note.account)
            
            # Map apple-notes-parser Note to NoteLens Note format
            note_dict = {
                # Required fields for NoteLens Note model - ensure proper types
                'account_key': int(account_data.get('id', 0) or 0),
                'account': str(account_data.get('name', 'Unknown') or 'Unknown'),
                'folder_key': int(folder_data.get('id', 0) or 0),
                'folder': str(folder_data.get('name', 'Unknown') or 'Unknown'),
                'note_id': int(note.note_id or 0),
                'uuid': str(note.uuid or ''),
                'primary_key': int(note.id or 0),  # Use apple-notes-parser's id as primary key
                'creation_time': note.creation_date,
                'modify_time': note.modification_date,
                
                # Optional CloudKit fields (not available in python library - use empty strings)
                'cloudkit_creator_id': '',
                'cloudkit_modifier_id': '',
                'cloudkit_last_modified_device': '',
                
                # Boolean fields
                'is_pinned': note.is_pinned,
                'is_password_protected': note.is_password_protected,
                
                # Content fields - ensure no None values
                'title': note.title or '',
                'plaintext': note.content or '',  # apple-notes-parser uses 'content'
                'html': getattr(note, 'html_content', '') or '',  # HTML might not be available
                
                # Lists and complex fields - ensure empty lists instead of None
                'embedded_objects': self._convert_attachments_to_embedded_objects(note.attachments or []),
                'hashtags': note.tags or [],  # apple-notes-parser calls them 'tags'
                'mentions': note.mentions or [],
            }
            
            converted_notes[note.uuid] = note_dict
            
        return converted_notes
    
    def _convert_folders(self) -> Dict[str, Dict]:
        """Convert apple-notes-parser Folder objects to NoteLens format."""
        converted_folders = {}
        
        for folder in self.parser.folders:
            folder_dict = {
                'id': getattr(folder, 'id', None),
                'name': folder.name,
                'uuid': folder.uuid,
                'parent_id': folder.parent_id,
                'account_id': folder.account.id if folder.account else None,
                'account_name': folder.account.name if folder.account else 'Unknown'
            }
            converted_folders[folder.uuid] = folder_dict
            
        return converted_folders
    
    def _convert_accounts(self) -> Dict[str, Dict]:
        """Convert apple-notes-parser Account objects to NoteLens format."""
        converted_accounts = {}
        
        for account in self.parser.accounts:
            account_dict = {
                'id': account.id,
                'name': account.name,
                'identifier': account.identifier,
                'user_record_name': account.user_record_name
            }
            converted_accounts[account.identifier] = account_dict
            
        return converted_accounts
    
    def _get_folder_data(self, folder) -> Dict:
        """Get folder data, handling None case."""
        if not folder:
            return {'id': 0, 'name': 'Unknown', 'uuid': 'unknown'}
        
        return {
            'id': getattr(folder, 'id', 0) or 0,
            'name': folder.name or 'Unknown',
            'uuid': folder.uuid or 'unknown'
        }
    
    def _get_account_data(self, account) -> Dict:
        """Get account data, handling None case."""  
        if not account:
            return {'id': 0, 'name': 'Unknown', 'identifier': 'unknown'}
        
        return {
            'id': account.id or 0,
            'name': account.name or 'Unknown',
            'identifier': account.identifier or 'unknown'
        }
    
    def _convert_attachments_to_embedded_objects(self, attachments: List) -> List[Dict]:
        """
        Convert apple-notes-parser Attachment objects to embedded_objects format.
        
        This is a best-effort conversion as the embedded_objects structure
        from the Ruby parser may differ from attachment metadata.
        """
        embedded_objects = []
        
        for attachment in attachments:
            embedded_obj = {
                'id': attachment.id or 0,
                'filename': attachment.filename or '',
                'file_size': attachment.file_size or 0,
                'type_uti': attachment.type_uti or '',
                'creation_date': attachment.creation_date.isoformat() if attachment.creation_date else '',
                'modification_date': attachment.modification_date.isoformat() if attachment.modification_date else '',
                'uuid': attachment.uuid or '',
                'is_remote': bool(attachment.is_remote),
                'remote_url': attachment.remote_url or '',
                'mime_type': attachment.mime_type or '',
                'file_extension': attachment.file_extension or '',
                'is_image': bool(attachment.is_image),
                'is_video': bool(attachment.is_video),
                'is_audio': bool(attachment.is_audio),
                'is_document': bool(attachment.is_document)
            }
            embedded_objects.append(embedded_obj)
            
        return embedded_objects