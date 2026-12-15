"""Windows DPAPI: user-scoped encryption, no plaintext fallback."""
import os
import ctypes
from ctypes import wintypes

class VaultError(RuntimeError):
    pass

class DATA_BLOB(ctypes.Structure):
    _fields_=[('cbData',wintypes.DWORD),('pbData',ctypes.POINTER(ctypes.c_ubyte))]

class WindowsVault:
    @property
    def available(self):
        return os.name=='nt'

    def _transform(self,data,protect):
        if not self.available: raise VaultError('Proteção de credenciais disponível somente no Windows')
        if not isinstance(data,bytes) or not data or len(data)>2_000_000:
            raise VaultError('Dados do cofre inválidos')
        crypt=ctypes.WinDLL('crypt32',use_last_error=True)
        kernel=ctypes.WinDLL('kernel32',use_last_error=True)
        blob_ptr=ctypes.POINTER(DATA_BLOB)
        buf=(ctypes.c_ubyte*len(data)).from_buffer_copy(data)
        source=DATA_BLOB(len(data),ctypes.cast(buf,ctypes.POINTER(ctypes.c_ubyte)))
        result=DATA_BLOB()
        kernel.LocalFree.argtypes=[ctypes.c_void_p]
        kernel.LocalFree.restype=ctypes.c_void_p
        try:
            if protect:
                fn=crypt.CryptProtectData
                fn.argtypes=[blob_ptr,wintypes.LPCWSTR,blob_ptr,ctypes.c_void_p,ctypes.c_void_p,wintypes.DWORD,blob_ptr]
                fn.restype=wintypes.BOOL
                ok=fn(ctypes.byref(source),'Arquiteto Infinity API credentials',None,None,None,1,ctypes.byref(result))
            else:
                fn=crypt.CryptUnprotectData
                fn.argtypes=[blob_ptr,ctypes.c_void_p,blob_ptr,ctypes.c_void_p,ctypes.c_void_p,wintypes.DWORD,blob_ptr]
                fn.restype=wintypes.BOOL
                ok=fn(ctypes.byref(source),None,None,None,None,1,ctypes.byref(result))
            if not ok: raise VaultError('Windows não conseguiu '+('proteger' if protect else 'recuperar')+' as credenciais')
            return ctypes.string_at(result.pbData,result.cbData)
        finally:
            ctypes.memset(buf,0,len(data))
            if result.pbData:
                if not protect: ctypes.memset(result.pbData,0,result.cbData)
                kernel.LocalFree(ctypes.cast(result.pbData,ctypes.c_void_p))

    def encrypt(self,data): return self._transform(data,True)
    def decrypt(self,data): return self._transform(data,False)
