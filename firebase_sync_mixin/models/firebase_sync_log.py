# -*- coding: utf-8 -*-

from odoo import models, fields

class FirebaseSyncLog(models.Model):
    _name = "firebase.sync.log"
    _description = "Firebase Synchronization Log"

    _res_model = 'model_name'
    collection_name = fields.Char(string="Collection Name")
    model_name = fields.Char(string="Model")
    action = fields.Selection(
        [('sync', 'Synchronization'), ('unlink', 'Delete')],
        string="Action",
        required=True
    )
    record_count = fields.Integer(string="Record Count")
    sync_date = fields.Datetime(string="Sync Date", default=fields.Datetime.now)
    documentids_list = fields.Char(string='Data List')
