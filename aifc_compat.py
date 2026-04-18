"""
Compatibility shims for modules removed in Python 3.13
This provides minimal stubs so speech_recognition can import them.
"""
import sys

# Create a minimal aifc module stub
class AifcStub:
    """Minimal stub for aifc module"""
    @staticmethod
    def open(*args, **kwargs):
        raise NotImplementedError("aifc module not available in Python 3.13+")
    
    @staticmethod
    def openfp(*args, **kwargs):
        raise NotImplementedError("aifc module not available in Python 3.13+")

# Create a minimal audioop module stub
class AudioopStub:
    """Minimal stub for audioop module"""
    @staticmethod
    def add(*args, **kwargs):
        raise NotImplementedError("audioop module not available in Python 3.13+")
    
    @staticmethod
    def adpcm2lin(*args, **kwargs):
        raise NotImplementedError("audioop module not available in Python 3.13+")
    
    @staticmethod
    def alaw2lin(*args, **kwargs):
        raise NotImplementedError("audioop module not available in Python 3.13+")
    
    @staticmethod
    def avg(*args, **kwargs):
        raise NotImplementedError("audioop module not available in Python 3.13+")
    
    @staticmethod
    def avgpp(*args, **kwargs):
        raise NotImplementedError("audioop module not available in Python 3.13+")
    
    @staticmethod
    def bias(*args, **kwargs):
        raise NotImplementedError("audioop module not available in Python 3.13+")
    
    @staticmethod
    def cross(*args, **kwargs):
        raise NotImplementedError("audioop module not available in Python 3.13+")
    
    @staticmethod
    def findfactor(*args, **kwargs):
        raise NotImplementedError("audioop module not available in Python 3.13+")
    
    @staticmethod
    def findfit(*args, **kwargs):
        raise NotImplementedError("audioop module not available in Python 3.13+")
    
    @staticmethod
    def findmax(*args, **kwargs):
        raise NotImplementedError("audioop module not available in Python 3.13+")
    
    @staticmethod
    def getsample(*args, **kwargs):
        raise NotImplementedError("audioop module not available in Python 3.13+")
    
    @staticmethod
    def lin2adpcm(*args, **kwargs):
        raise NotImplementedError("audioop module not available in Python 3.13+")
    
    @staticmethod
    def lin2alaw(*args, **kwargs):
        raise NotImplementedError("audioop module not available in Python 3.13+")
    
    @staticmethod
    def lin2lin(*args, **kwargs):
        raise NotImplementedError("audioop module not available in Python 3.13+")
    
    @staticmethod
    def lin2ulaw(*args, **kwargs):
        raise NotImplementedError("audioop module not available in Python 3.13+")
    
    @staticmethod
    def max(*args, **kwargs):
        raise NotImplementedError("audioop module not available in Python 3.13+")
    
    @staticmethod
    def maxpp(*args, **kwargs):
        raise NotImplementedError("audioop module not available in Python 3.13+")
    
    @staticmethod
    def minmax(*args, **kwargs):
        raise NotImplementedError("audioop module not available in Python 3.13+")
    
    @staticmethod
    def mul(*args, **kwargs):
        raise NotImplementedError("audioop module not available in Python 3.13+")
    
    @staticmethod
    def ratecv(*args, **kwargs):
        raise NotImplementedError("audioop module not available in Python 3.13+")
    
    @staticmethod
    def reverse(*args, **kwargs):
        raise NotImplementedError("audioop module not available in Python 3.13+")
    
    @staticmethod
    def rms(*args, **kwargs):
        raise NotImplementedError("audioop module not available in Python 3.13+")
    
    @staticmethod
    def tomono(*args, **kwargs):
        raise NotImplementedError("audioop module not available in Python 3.13+")
    
    @staticmethod
    def tostereo(*args, **kwargs):
        raise NotImplementedError("audioop module not available in Python 3.13+")
    
    @staticmethod
    def ulaw2lin(*args, **kwargs):
        raise NotImplementedError("audioop module not available in Python 3.13+")

# Create module-like objects
aifc_module = type(sys)('aifc')
aifc_module.open = AifcStub.open
aifc_module.openfp = AifcStub.openfp

audioop_module = type(sys)('audioop')
for attr in dir(AudioopStub):
    if not attr.startswith('_'):
        setattr(audioop_module, attr, getattr(AudioopStub, attr))

# Inject into sys.modules before speech_recognition tries to import them
sys.modules['aifc'] = aifc_module
sys.modules['audioop'] = audioop_module

