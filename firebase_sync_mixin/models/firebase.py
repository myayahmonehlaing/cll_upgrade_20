import logging
import os
from datetime import date, datetime
from pathlib import Path

import firebase_admin
from firebase_admin import credentials, firestore, get_app, initialize_app

DEFAULT_FILE_NAME = "firebase_key.json"
DEFAULT_DIR = "firebase_sync_mixin/key"

_logger = logging.getLogger(__name__)

data_filter = lambda doc, data: {k: v for k, v in data.items() if k in doc._data}


def get_file_path(file_name=DEFAULT_FILE_NAME):
    """Get default file path

    Args:
        file_name (str, optional): Name of the firebase key file. Defaults to DEFAULT_FILE_NAME.

    Returns:
        None
    """
    path = Path(os.path.dirname(__file__))
    return os.path.join(path.parent.parent.absolute(), DEFAULT_DIR, file_name)


class FirebaseConnector:
    def __init__(self, file_name: str = DEFAULT_FILE_NAME):
        self.service_account_key_path = get_file_path(file_name=file_name)
        self.db = None

    def connect(self):
        try:
            # Initialize Firebase Admin SDK
            cred = credentials.Certificate(self.service_account_key_path)
            initialize_app(cred)
            self.db = firestore.client()
            return True
        except Exception as e:
            # Log or handle the error appropriately
            _logger.error("Error initializing Firebase:", e)
            return False

    def disconnect(self):
        try:
            # Close Firebase connection
            firebase_admin.delete_app(get_app())
            self.db = None
            return True
        except Exception as e:
            # Log or handle the error appropriately
            _logger.error("Error disconnecting from Firebase:", e)
            return False

    def __enter__(self):
        # Connect to Firebase when entering the context
        if not self.connect():
            raise RuntimeError("Failed to connect to Firebase")
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        # Disconnect from Firebase when exiting the context
        self.disconnect()

    def sync_data(self, data, collection_name):
        """_summary_
        Sync data to Firebase Firestore.

        Args:
            data (dict): Data to sync to Firebase.
            collection_name (str): Name of the collection to sync data to.

        Returns:
            bool: True if the data was synced successfully, False otherwise.
        """
        try:
            # Perform batch writes
            batch = self.db.batch()
            for item in data:
                # Construct document reference
                doc_ref = self.db.collection(collection_name).document(
                    document_id=str(item["id"]) if "id" in item else None
                )
                # Add set operation to batch
                batch.set(doc_ref, item)

            # Commit batch
            batch.commit()
            return True
        except Exception as e:
            _logger.error("Error syncing data with Firebase:", e)
            return False

    def get_collection_documents(self, collection_name):
        """
        Get documents in Firebase Firestore by collection name.

        Args:
            data (dict): Data to sync to Firebase.
            collection_name (str): Name of the collection containing the document.

        Returns:
            list: recordset if the update was successful, False otherwise.
        """
        try:
            # Get document
            collection_ref = self.db.collection(collection_name)
            docs = collection_ref.get()
            if docs:
                return docs
        except Exception as e:
            # Log or handle the error appropriately
            _logger.error("Error getting document from Firebase:", e)
            return False

    def create_document(self, document_id, collection_name, data):
        """
        Create a document in Firebase Firestore by its ID.

        Args:
            data (dict): Data to sync to Firebase.
            collection_name (str): Name of the collection containing the document.
            document_id (str): ID of the document to update.

        Returns:
            bool: True if the update was successful, False otherwise.
        """
        try:
            # Create document
            self.db.collection(collection_name).document(document_id).set(data)
            return True
        except Exception as e:
            # Log or handle the error appropriately
            _logger.error("Error creating document in Firebase:", e)
            return False

    def update_document(self, collection_name, document_id, data):
        """
        Update a document in Firebase Firestore by its ID.

        Args:
            collection_name (str): Name of the collection containing the document.
            document_id (str): ID of the document to update.
            data (dict): Dictionary representing the data to update in the document.

        Returns:
            bool: True if the update was successful, False otherwise.
        """
        try:
            # Construct document reference
            doc_ref = self.db.collection(collection_name).document(document_id)
            doc = doc_ref.get()
            # Update document
            if doc.exists:
                # Create a dictionary for the update with only the keys that exist in the document
                update_data_filtered = data_filter(doc=doc, data=data)
                # Update the document with the filtered update data
                if update_data_filtered:
                    doc_ref.update(update_data_filtered)
            return True
        except Exception as e:
            # Log or handle the error appropriately
            _logger.error("Error updating document in Firebase:", e)
            return False

    def delete_document(self, collection_name, document_id):
        """
        Delete a document in Firebase Firestore by its ID.

        Args:
            collection_name (str): Name of the collection containing the document.
            document_id (str): ID of the document to update.

        Returns:
            bool: True if the update was successful, False otherwise.
        """
        try:
            # Construct document reference
            doc_ref = self.db.collection(collection_name).document(document_id)
            doc = doc_ref.get()
            # Update document
            if doc.exists:
                doc_ref.delete()
            return True
        except Exception as e:
            # Log or handle the error appropriately
            _logger.error("Error deleting document in Firebase:", e)
            return False


@staticmethod
def preprocess_record(record):
    processed_data = {}
    for field_name, field_value in record.items():
        if isinstance(field_value, date) or isinstance(field_value, datetime):
            field_date = datetime.strftime(field_value, "%Y_%m_%d%H_%M_%S_%f")
            field_value = datetime.strptime(field_date, "%Y_%m_%d%H_%M_%S_%f")
        processed_data[field_name] = field_value
    return processed_data
