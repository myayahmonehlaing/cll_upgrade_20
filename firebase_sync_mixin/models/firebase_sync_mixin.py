# -*- coding: utf-8 -*-

from odoo import api, models, fields


class FirebaseSyncConfig(models.Model):
    _name = "firebase.sync.config"
    _description = "Firebase Sync Config"

    collection_name = fields.Char(string="Collection Name")
    model_name = fields.Char(string="Model")
    field_list = fields.Text(string="Required List")

    def get_config_firebase(self, model_name):
        config_id = self.search([("model_name", "=", model_name)])
        if config_id:
            return config_id.collection_name, config_id.field_list
        return False, False


class FirebaseSyncMixin(models.Model):
    _name = "firebase.sync.mixin"
    _description = "Firebase Sync Mixin"

    @api.model_create_multi
    def create(self, vals):
        collection_name, fields = self.env["firebase.sync.config"].get_config_firebase(
            model_name=self._name
        )
        records = super(FirebaseSyncMixin, self).create(vals)
        if self.env.context.get('from_systray'):
            return records
        #Skip for zkt attendances
        elif records and collection_name and fields and not self.env.context.get('from_zkt'):
            for record in records:
                self.env["firebase.model"].sync_with_firebase_create(
                    document_id=str(record.id),
                    data=record.read(eval(fields))[0],
                    collection=collection_name,
                    fields=eval(fields),
                )
        return records

    def write(self, vals):
        collection_name, _ = self.env["firebase.sync.config"].get_config_firebase(
            model_name=self._name
        )
        date_fields = eval(self.env["ir.config_parameter"].sudo().get_param(
            "firebase_sync_mixin.date_fields", []
        ))

        result = super(FirebaseSyncMixin, self).write(vals)
        if self.env.context.get('from_systray'):
            return result
        if result and collection_name and not self.env.context.get('from_zkt'):
            for record in self:
                self.env["firebase.model"].sync_with_firebase_update(
                    data=vals, document_id=str(record.id), collection=collection_name, fields=date_fields
                )
        return result

    def unlink(self):
        collection_name, _ = self.env["firebase.sync.config"].get_config_firebase(
            model_name=self._name
        )
        records = self.mapped('id')
        result= super(FirebaseSyncMixin, self).unlink()
        if result and collection_name:
            for record in records:
                self.env["firebase.model"].sync_with_firebase_delete(
                    document_id=str(record), collection=collection_name
                )
        return result
