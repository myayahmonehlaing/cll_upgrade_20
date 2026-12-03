# -*- coding: utf-8 -*-

import logging

from odoo import models, api

from odoo import models, fields

from ..dataclasses.datamodels import SyncStatus, OperationType
_logger = logging.getLogger(__name__)

class FirebaseSyncQueue(models.Model):
    _name = "firebase.sync.queue"
    _description = "Firebase Sync Queue"

    record_id = fields.Integer()
    data = fields.Json('Record Data')  # Use jsonb instead of text
    collection_name = fields.Char('Collection Name')
    state = fields.Selection(selection=SyncStatus.get_selection(), default='pending', string='Status')
    operation = fields.Selection(selection=OperationType.get_selection(), string='Operation Type')

    @api.model
    def retry_sync(self, size=300):
        # Get all records in the queue with a state of 'failed' or 'pending'
        queue_records = self.search([('state', 'in', ['failed', 'pending'])], limit=size)

        for record in queue_records:
            # Try to sync the record with Firebase``
            try:
                firebase_model = self.env['firebase.model'].with_context(is_retry=True)
                if record.collection_name:
                    if record.operation == 'create' and record.data:
                        firebase_model.sync_with_firebase_create(
                            document_id=str(record.record_id),
                            data=record.data,  # Use the jsonb data directly
                            collection=record.collection_name,
                        )
                    elif record.operation == 'write' and record.data:
                        firebase_model.sync_with_firebase_update(
                            data=record.data,  # Use the jsonb data directly
                            document_id=str(record.record_id),
                            collection=record.collection_name,
                        )
                    elif record.operation == 'unlink':
                        firebase_model.sync_with_firebase_delete(
                            document_id=str(record.record_id),
                            collection=record.collection_name
                        )
                    # If sync is successful, update the state to 'success' and remove the record from the queue
                    record.state = 'success'
                    record.unlink()
            except Exception as e:
                # If sync fails, update the state to 'failed' and log the error
                record.state = 'failed'
                _logger.error("Error syncing data with Firebase: %s", e)

    @api.model
    def cron_retry_sync(self):
        self.retry_sync()
