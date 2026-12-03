from .enum_ext import EnumExt

class SyncStatus(EnumExt):
    PENDING = ('pending', 'Pending')
    FAILED = ('failed', 'Failed')
    SUCCESS = ('success', 'Success')

class OperationType(EnumExt):
    CREATE =("create", "Create")
    UPDATE =("write", "Update")
    DELETE =("unlink", "Delete")
