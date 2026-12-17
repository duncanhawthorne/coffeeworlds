from __future__ import absolute_import
from .Errors import *
try:    import six.moves.cPickle as pickle
except Exception: import pickle as pickle

class Packet:
    def __init__(self,data):
        self.data = data

def send_data(sock,data):
    #pickle data
    try:
        data = pickle.dumps(Packet(data))
        data = str(len(data)).encode("ascii")+b"||"+data
    except Exception:
        sock.close()
        raise PickleError("The data could not be pickled.")
    #send data
    try:
        sock.sendall(data)
    except Exception:
        sock.close()
        raise SocketError("Connection is broken; data could not be sent!")
def receive_data(sock):
    # Read the delimiter separately so fragmented headers and payloads are handled.
    try:
        header = b""
        while not header.endswith(b"||"):
            chunk = sock.recv(1)
            if not chunk:
                raise EOFError
            header += chunk
        size = int(header[:-2])
        if size < 0:
            raise ValueError

        chunks = []
        remaining = size
        while remaining:
            chunk = sock.recv(min(1024, remaining))
            if not chunk:
                raise EOFError
            chunks.append(chunk)
            remaining -= len(chunk)
        buf = b"".join(chunks)
    except Exception:
        sock.close()
        raise SocketError("Connection is broken; data could not be received!")
    #unpickle data
    try:
        data = pickle.loads(buf).data
        return data
    except Exception:
        sock.close()
        raise PickleError("The data could not be unpickled.")
