"""
Service layer for managing notes and vector search operations.
"""
from typing import List, Optional, Dict
import logging
import json

from chromadb.errors import DuplicateIDError

from ..core.models import Note
from ..core.database import DatabaseManager, FakeEmbeddingGenerator
from ..core.config import config

logger = logging.getLogger(__name__)


class NoteService:
    """Service class for managing notes and performing vector searches."""

    def __init__(self, db_manager: DatabaseManager):
        """
        Initialize the notes service.

        Args:
            db_manager: Database manager instance.
        """
        self.db_manager = db_manager
        logger.info("Note service initialized")

    def is_available(self) -> bool:
        """
        Check if the service is available.

        Returns:
            True if available, False otherwise
        """
        try:
            self.db_manager.get_connection()
            return True
        except Exception as e:
            logger.error("Database not available: %s", e)
            return False

    def _note_to_chroma_format(self, note: Note) -> tuple[str, str, Dict]:
        """
        Convert a Note object to ChromaDB format.

        Args:
            note: Note object to convert

        Returns:
            Tuple of (document_id, document_content, metadata)
        """
        # Use UUID as document ID
        doc_id = note.uuid
        
        # Use plaintext as document content
        doc_content = note.plaintext
        
        # Convert all other fields to metadata - ensure no None values for ChromaDB
        metadata = {
            "account_key": note.account_key,
            "account": note.account or "",
            "folder_key": note.folder_key,
            "folder": note.folder or "",
            "note_id": note.note_id,
            "primary_key": note.primary_key,
            "creation_time": note.creation_time.isoformat() if note.creation_time else "",
            "modify_time": note.modify_time.isoformat() if note.modify_time else "",
            "cloudkit_creator_id": note.cloudkit_creator_id or "",
            "cloudkit_modifier_id": note.cloudkit_modifier_id or "",
            "cloudkit_last_modified_device": note.cloudkit_last_modified_device or "",
            "is_pinned": bool(note.is_pinned),
            "is_password_protected": bool(note.is_password_protected),
            "title": note.title or "",
            "html": note.html or "",
            # Serialize complex fields as JSON strings for metadata
            "embedded_objects": str(note.embedded_objects) if note.embedded_objects else "[]",
            "hashtags": ",".join(note.hashtags) if note.hashtags else "",
            "mentions": ",".join(note.mentions) if note.mentions else "",
        }
        
        return doc_id, doc_content, metadata

    def _chroma_result_to_note(self, doc_id: str, document: str, metadata: Dict) -> Note:
        """
        Convert ChromaDB result to Note object.

        Args:
            doc_id: Document ID (UUID)
            document: Document content (plaintext)
            metadata: Document metadata

        Returns:
            Note object
        """
        # Reconstruct Note data from ChromaDB result
        note_data = {
            "uuid": doc_id,
            "plaintext": document,
            "account_key": metadata.get("account_key"),
            "account": metadata.get("account"),
            "folder_key": metadata.get("folder_key"),
            "folder": metadata.get("folder"),
            "note_id": metadata.get("note_id"),
            "primary_key": metadata.get("primary_key"),
            "creation_time": metadata.get("creation_time"),
            "modify_time": metadata.get("modify_time"),
            "cloudkit_creator_id": metadata.get("cloudkit_creator_id"),
            "cloudkit_modifier_id": metadata.get("cloudkit_modifier_id"),
            "cloudkit_last_modified_device": metadata.get("cloudkit_last_modified_device"),
            "is_pinned": metadata.get("is_pinned", False),
            "is_password_protected": metadata.get("is_password_protected", False),
            "title": metadata.get("title", ""),
            "html": metadata.get("html", ""),
            # Parse complex fields from metadata
            "embedded_objects": json.loads(metadata.get("embedded_objects", "[]")) if metadata.get("embedded_objects") != "[]" else [],
            "hashtags": [tag.strip() for tag in metadata.get("hashtags", "").split(",") if tag.strip()],
            "mentions": [mention.strip() for mention in metadata.get("mentions", "").split(",") if mention.strip()],
        }
        
        return Note(**note_data)

    def _chroma_results_to_search_format(self, chroma_result) -> List[Dict]:
        """
        Convert ChromaDB query results to search format.

        Args:
            chroma_result: ChromaDB query result

        Returns:
            List of search results with similarity scores
        """
        results = []
        
        # ChromaDB returns results in lists
        ids = chroma_result.get('ids', [[]])[0] if chroma_result.get('ids') else []
        documents = chroma_result.get('documents', [[]])[0] if chroma_result.get('documents') else []
        metadatas = chroma_result.get('metadatas', [[]])[0] if chroma_result.get('metadatas') else []
        distances = chroma_result.get('distances', [[]])[0] if chroma_result.get('distances') else []
        
        for i in range(len(ids)):
            doc_id = ids[i] if i < len(ids) else None
            document = documents[i] if i < len(documents) else ""
            metadata = metadatas[i] if i < len(metadatas) else {}
            distance = distances[i] if i < len(distances) else 0.0
            
            if doc_id:
                result = {
                    'id': metadata.get('primary_key'),
                    'uuid': doc_id,
                    'title': metadata.get('title', ''),
                    'plaintext': document,
                    'html': metadata.get('html', ''),
                    'creation_time': metadata.get('creation_time'),
                    'modify_time': metadata.get('modify_time'),
                    'is_pinned': metadata.get('is_pinned', False),
                    # Convert distance to similarity score (lower distance = higher similarity)
                    'similarity_score': max(0.0, 1.0 - distance)
                }
                results.append(result)
        
        return results


    def create_note(self, note: Note) -> Note:
        """
        Create a new note and generate its embedding.

        Args:
            note: Note object to create

        Returns:
            Created note
        """
        try:
            collection = self.db_manager.get_collection()
            
            # Convert note to ChromaDB format
            doc_id, doc_content, metadata = self._note_to_chroma_format(note)
            
            # Add to ChromaDB collection (embeddings generated automatically)
            collection.add(
                ids=[doc_id],
                documents=[doc_content], 
                metadatas=[metadata]
            )
            
            logger.info("Created note: %s", note.title)
            return note

        except DuplicateIDError:
            logger.error("Note with UUID %s already exists", note.uuid)
            raise ValueError(f"Note with UUID {note.uuid} already exists")
        except Exception as e:
            logger.error("Failed to create note: %s", e)
            raise

    def update_note(self, note: Note) -> None:
        """
        Update an existing note and its embedding.

        Args:
            note: Updated note data
        """
        try:
            collection = self.db_manager.get_collection()
            
            # Convert note to ChromaDB format
            doc_id, doc_content, metadata = self._note_to_chroma_format(note)
            
            # Update in ChromaDB collection (embeddings updated automatically)
            collection.update(
                ids=[doc_id],
                documents=[doc_content],
                metadatas=[metadata]
            )
            
            logger.info("Updated note: %s", note.title)
            
        except Exception as e:
            logger.error("Failed to update note: %s", e)
            raise

    def delete_note(self, uuid: str) -> None:
        """
        Delete a note and its embedding.

        Args:
            uuid: UUID of the note to delete
        """
        try:
            collection = self.db_manager.get_collection()
            
            # Delete from ChromaDB collection (removes document and embedding)
            collection.delete(ids=[uuid])
            
            logger.info("Deleted note with UUID: %s", uuid)

        except Exception as e:
            logger.error("Failed to delete note: %s", e)
            raise

    def get_note(self, uuid: str) -> Optional[Note]:
        """
        Retrieve a note by its UUID.

        Args:
            uuid: UUID of the note to retrieve

        Returns:
            Note object if found, None otherwise
        """
        try:
            collection = self.db_manager.get_collection()
            
            # Get document from ChromaDB
            result = collection.get(
                ids=[uuid],
                include=["documents", "metadatas"]
            )
            
            # Check if document was found
            if not result['ids'] or len(result['ids'][0]) == 0:
                return None
            
            # Transform ChromaDB result back to Note object
            doc_id = result['ids'][0][0]
            document = result['documents'][0][0] if result['documents'][0] else ""
            metadata = result['metadatas'][0][0] if result['metadatas'][0] else {}
            
            return self._chroma_result_to_note(doc_id, document, metadata)
            
        except Exception as e:
            logger.error("Failed to retrieve note: %s", str(e))
            raise

    def get_notes_by_uuids(self, uuids: List[str]) -> List[Note]:
        """Retrieve multiple notes by their UUIDs.

        Args:
            uuids: List of UUIDs to retrieve

        Returns:
            List of Note objects
        """
        try:
            collection = self.db_manager.get_collection()
            
            # Get documents from ChromaDB
            result = collection.get(
                ids=uuids,
                include=["documents", "metadatas"]
            )
            
            notes = []
            if result['ids'] and len(result['ids'][0]) > 0:
                # Transform ChromaDB results back to Note objects
                for i in range(len(result['ids'][0])):
                    doc_id = result['ids'][0][i]
                    document = result['documents'][0][i] if result['documents'][0] else ""
                    metadata = result['metadatas'][0][i] if result['metadatas'][0] else {}
                    
                    note = self._chroma_result_to_note(doc_id, document, metadata)
                    notes.append(note)
            
            return notes
            
        except Exception as e:
            logger.error("Error retrieving notes: %s", str(e))
            raise

    def search_notes(self, query: str, limit: int = 10) -> List[Dict]:
        """
        Perform semantic search on notes.

        Args:
            query: Search query text
            limit: Maximum number of results to return

        Returns:
            List of notes with their similarity scores
        """
        try:
            collection = self.db_manager.get_collection()
            
            # Perform semantic search using ChromaDB (handles embedding generation automatically)
            chroma_results = collection.query(
                query_texts=[query],
                n_results=limit,
                include=["documents", "metadatas", "distances"]
            )
            
            # Transform ChromaDB results to expected search format
            return self._chroma_results_to_search_format(chroma_results)
            
        except Exception as e:
            logger.error("Failed to search notes: %s", e)
            raise

    def find_similar_notes(self, note_uuid: str, limit: int = 5) -> List[Dict]:
        """
        Find notes similar to a given note.

        Args:
            note_uuid: UUID of the reference note
            limit: Maximum number of similar notes to return

        Returns:
            List of similar notes with their similarity scores
        """
        try:
            collection = self.db_manager.get_collection()
            
            # First get the reference note's document content
            ref_result = collection.get(
                ids=[note_uuid],
                include=["documents"]
            )
            
            if not ref_result['ids'] or len(ref_result['ids'][0]) == 0:
                return []
            
            ref_document = ref_result['documents'][0][0] if ref_result['documents'][0] else ""
            if not ref_document:
                return []
            
            # Find similar notes using the reference document's text
            # Request limit+1 to account for potentially including the reference note
            chroma_results = collection.query(
                query_texts=[ref_document],
                n_results=limit + 1,
                include=["documents", "metadatas", "distances"]
            )
            
            # Transform results and filter out the reference note
            all_results = self._chroma_results_to_search_format(chroma_results)
            
            # Filter out the reference note and limit results
            similar_notes = [
                result for result in all_results 
                if result['uuid'] != note_uuid
            ][:limit]
            
            return similar_notes
            
        except Exception as e:
            logger.error("Failed to find similar notes: %s", e)
            raise
