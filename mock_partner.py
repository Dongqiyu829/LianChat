"""Example external consumer. No chat login, local files or server imports."""
from urllib.parse import urlsplit
import json

def read_catalog(get):
    info=get('/integration/v1/info')
    if (info.get('version')!=1 or info.get('privateAI') is not False
            or info.get('moderation') is not False):
        raise ValueError('incompatible server')
    items=get('/integration/v1/services')['items']
    if not isinstance(items,list) or len(items)>1:
        raise ValueError('invalid catalog')
    for item in items:
        if set(item)!={'title','url'} or not 1<=len(item['title'])<=32:
            raise ValueError('invalid card')
        url=urlsplit(item['url'])
        if url.scheme!='https' or not url.hostname or url.username or url.password or url.query or url.fragment:
            raise ValueError('invalid destination')
    return items

if __name__=='__main__':
    fixtures={'/integration/v1/info':{'version':1,'privateAI':False,'moderation':False},
              '/integration/v1/services':{'items':[{'title':'Example','url':'https://example.org/help'}]}}
    print(json.dumps(read_catalog(fixtures.__getitem__)))
