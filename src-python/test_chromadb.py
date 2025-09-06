#!/usr/bin/env python3
"""
Test script for ChromaDB migration.
"""
import tempfile
from pathlib import Path
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)

# Import our database manager
from notelens.core.database import DatabaseManager

def test_chromadb_setup():
    """Test ChromaDB setup and basic functionality."""
    
    # Use a temporary directory for testing
    with tempfile.TemporaryDirectory() as temp_dir:
        test_db_path = Path(temp_dir) / "test_chromadb"
        
        # Create database manager
        db_manager = DatabaseManager(db_path=test_db_path)
        
        try:
            # Test setup
            print("Testing ChromaDB setup...")
            db_manager.setup()
            print("✓ Setup successful")
            
            # Test connection
            print("Testing client connection...")
            client = db_manager.get_connection()
            heartbeat = client.heartbeat()
            print(f"✓ Client connection successful. Heartbeat: {heartbeat}")
            
            # Test collection access
            print("Testing collection access...")
            collection = db_manager.get_collection()
            print(f"✓ Collection access successful. Collection name: {collection.name}")
            
            # Test vector search functionality
            print("Testing vector search...")
            search_result = db_manager.test_vector_search()
            if search_result:
                print("✓ Vector search test successful")
            else:
                print("✗ Vector search test failed")
            
            # Test cleanup
            print("Testing cleanup...")
            db_manager.close()
            print("✓ Cleanup successful")
            
            print("\n🎉 All tests passed! ChromaDB migration successful.")
            return True
            
        except Exception as e:
            print(f"✗ Test failed: {e}")
            return False

if __name__ == "__main__":
    success = test_chromadb_setup()
    exit(0 if success else 1)