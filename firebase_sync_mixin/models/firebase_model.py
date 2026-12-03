# -*- coding: utf-8 -*-
from datetime import date, datetime

import logging
from odoo import models, api, SUPERUSER_ID
from ..dataclasses.datamodels import OperationType
from .firebase import FirebaseConnector, preprocess_record

fields_check = lambda fields, data: {k: v for k, v in data.items() if k in fields}

get_firebase_ids = lambda docs : [doc.id for doc in docs]

_logger = logging.getLogger(__name__)

@staticmethod
def is_date_or_dt(date_string):
    if not date_string or isinstance(date_string, (date, datetime)):
        return date_string

    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(date_string, fmt)
        except ValueError:
            continue
    return None

@staticmethod
def update_dt_fields(record, date_fields= []):
    updated_data = {}
    for field_name, field_value in record.items():
        if field_name in date_fields:
            field_dt = is_date_or_dt(date_string=field_value)
            if field_dt:
                field_value = datetime.strptime(
                    datetime.strftime(field_dt, "%Y_%m_%d%H_%M_%S_%f"),
                    "%Y_%m_%d%H_%M_%S_%f"
                )
        updated_data[field_name] = field_value
    return updated_data

class FirebaseModel(models.Model):
    _name = "firebase.model"
    _description = "Firebase Model"

    def get_firebase_key(self):
        is_live = self.env['ir.config_parameter'].sudo().get_param('firebase_sync_mixin.is_live')
        return "firebase_key.json" if is_live else 'testing_key.json'

    def get_firebase_document_ids(self, db, collection_name):
        """Fetch all document IDs from Firebase."""
        collection_ref = db.collection(collection_name)
        docs = collection_ref.stream()
        return [doc.id for doc in docs]

    def get_odoo_record_ids(self, model_name):
        """Fetch all record IDs from Odoo."""
        odoo_records = self.env[model_name].sudo().search([])
        return [str(record.id) for record in odoo_records]  # Convert to string if Firebase IDs are strings

    def _create_sync_queue(self, **kwargs):
        return self.env['firebase.sync.queue'].create(kwargs)

    def _create_remove_log(self, **kwargs):
        return self.env['firebase.sync.log'].create(kwargs)

    def _handle_firebase_sync(self, operation, collection, document_id=None, data=None, fields=None):
        """Generalized method to handle Firebase sync for create, update, and delete."""
        if fields and not self.env.context.get('is_retry'):
            data = update_dt_fields(record=data, date_fields=fields) if operation == OperationType.UPDATE.x_name() else fields_check(fields, data)

        firebase_key = self.get_firebase_key()

        try:
            # Process fields only if retry context is absent

            # Initialize Firebase connector
            with FirebaseConnector(firebase_key) as firebase_connector:
                if operation == OperationType.CREATE.x_name():
                    data = preprocess_record(data) if not self.env.context.get('is_retry') else data
                    _logger.info("Syncing data with Firebase for document_id: %s", document_id)
                    synced = firebase_connector.create_document(collection_name=collection, data=data, document_id=document_id)
                elif operation == OperationType.UPDATE.x_name():
                    _logger.info("Syncing data with Firebase for document_id: %s", document_id)
                    synced = firebase_connector.update_document(collection_name=collection, data=data,document_id=document_id)
                elif operation == OperationType.DELETE.x_name():
                    _logger.info("Syncing data with Firebase for document_id: %s", document_id)
                    synced = firebase_connector.delete_document(collection_name=collection, document_id=document_id)

                if not synced:
                    self._create_sync_queue(record_id=int(document_id), data=data, collection_name=collection, operation=operation)
                    return False
                _logger.info("Done synced data with Firebase for document_id: %s", document_id)
                return True
        except Exception as e:
            self._create_sync_queue(record_id=int(document_id), data=data, collection_name=collection, operation=operation)
            _logger.error(f"Error {operation} data with Firebase: {e} {document_id}")
            return False

    @api.model
    def sync_with_firebase(
        self, collection="records", model=False, domain=[], fields=None
    ):
        domain = eval(domain) if domain else domain

        firebase_key = self.get_firebase_key()

        try:
            # Initialize Firebase Admin SDK
            with FirebaseConnector(firebase_key) as firebase_connector:
                if not model:
                    records = self.with_user(SUPERUSER_ID).search_read(domain, fields)
                elif model:
                    records = (
                        self.env[model]
                        .with_user(SUPERUSER_ID)
                        .search_read(domain, fields)
                    )

                # Organize data and perform batch writes
                record_list = [
                    preprocess_record(record) for record in records
                ]

                # Sync data with Firebase
                _logger.info(
                    "Syncing data with Firebase for total records: %s", len(record_list)
                )
                if not firebase_connector.sync_data(
                    collection_name=collection, data=record_list
                ):
                    return False
                return True

        except Exception as e:
            _logger.error("Error syncing data with Firebase: %s", e)
            return False

    @api.model
    def sync_with_firebase_create(self, document_id: str, data: dict, collection: str, fields=[]):
        return self._handle_firebase_sync(operation=OperationType.CREATE.x_name(), collection=collection, document_id=document_id, data=data, fields=fields)

    @api.model
    def sync_with_firebase_update(self, data: dict, document_id: str, collection: str, fields=[]):
        return self._handle_firebase_sync(operation=OperationType.UPDATE.x_name(), collection=collection, document_id=document_id, data=data, fields=fields)

    @api.model
    def sync_with_firebase_delete(self, document_id: str, collection: str):
        return self._handle_firebase_sync(operation=OperationType.DELETE.x_name(), collection=collection, document_id=document_id)

    @api.model
    def remove_firebase_sync(self, collection_list=[]):
        def get_config_domain(collection_name):
            return [('collection_name', '=ilike', collection_name)] if collection_name else []

        firebase_key = self.get_firebase_key()
        """Process synchronization for all configurations."""
        for collection_name in collection_list:
            try:
                with FirebaseConnector(firebase_key) as firebase_connector:

                    # Fetch all configurations
                    configs = self.env['firebase.sync.config'].search(get_config_domain(collection_name))
                    for config in configs:
                        model_name = config.model_name

                        # Step 1: Get all Firebase document IDs
                        firebase_docs = firebase_connector.get_collection_documents(collection_name=collection_name)
                        if firebase_docs:
                            firebase_ids = get_firebase_ids(firebase_docs)

                        # Step 2: Get all Odoo record IDs
                        odoo_ids = self.get_odoo_record_ids(model_name)

                        # Step 3: Find IDs to delete
                        ids_to_delete = list(set(firebase_ids) - set(odoo_ids)) if firebase_ids and odoo_ids else []

                        # Step 4: Delete documents from Firebase
                        deleted_count = len(ids_to_delete)
                        for record_id in ids_to_delete:
                            firebase_connector.delete_document(document_id=record_id, collection_name=collection_name)

                        if ids_to_delete:
                        # Log the result
                            self._create_remove_log(
                                collection_name=collection_name,
                                model_name=model_name,
                                action=OperationType.DELETE.x_name(),
                                record_count=deleted_count,
                                documentids_list=str(ids_to_delete)
                            )
                _logger.info("Done deleting data with Firebase [%s] documents", deleted_count)
                return True
            except Exception as e:
                _logger.error("Error %s %s documents with Firebase", OperationType.UPDATE.x_value(), deleted_count)
                return False
