"""Public origin validation for distribution. Never accept credentials or invite links."""
import ipaddress
import json
import re
import urllib.request

def main_origin(value: str) -> str:
    # Match the authority format accepted by the relay and the native URL filter.
    match=re.fullmatch(r'https://([a-z0-9.-]{1,253})(?::([0-9]{1,5}))?/?',value,re.ASCII|re.I)
    if not match:
        raise ValueError('请只输入 HTTPS 根地址，不要包含账号、路径、查询参数或邀请码。')
    host,port=match.groups()
    host=host.lower()
    if host.endswith(('.invalid','.localhost','.local')) or '.' not in host:
        raise ValueError('请使用收件人能够访问的主站域名。')
    if not all(re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?',part) for part in host.split('.')):
        raise ValueError('域名格式不正确。国际化域名请使用 ASCII 形式。')
    if re.fullmatch(r'(?:\d+|0x[0-9a-f]+)',host.rsplit('.',1)[1]):
        try:
            ip=ipaddress.IPv4Address(host)
        except ValueError:
            raise ValueError('请使用规范的域名或 IPv4 地址。') from None
        if ip.is_loopback or ip.is_unspecified or ip.is_link_local or ip.is_multicast or ip.is_reserved:
            raise ValueError('不可将本机回环、链路本地或保留地址打包为默认服务器。')
    if port is not None and (not 1<=int(port)<=65535 or str(int(port))!=port):
        raise ValueError('端口不正确。')
    return 'https://'+host+(':'+port if port and port!='443' else '')


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None


def verify_server(origin):
    """Only the public info endpoint. No cookies, tokens, or redirect following."""
    origin=main_origin(origin)
    try:
        req=urllib.request.Request(origin+'/v1/info',headers={'Accept':'application/json'})
        with urllib.request.build_opener(NoRedirect).open(req,timeout=8) as response:
            if response.status!=200 or response.headers.get_content_type()!='application/json':
                raise ValueError()
            raw=response.read(4097)
            if len(raw)>4096:
                raise ValueError()
            data=json.loads(raw)
    except (ValueError,OSError,RecursionError) as error:
        raise ValueError('无法通过 HTTPS 验证信道服务，未生成主站版。请先检查域名、证书和服务状态。') from error
    if not (isinstance(data,dict) and data.get('origin')==origin and data.get('demo') is False and
            isinstance(data.get('server'),str) and re.fullmatch('[0-9a-f]{32}',data['server'])):
        raise ValueError('站点来源或服务器标识不匹配，或该站仍处于模拟环境。未生成主站版。')
