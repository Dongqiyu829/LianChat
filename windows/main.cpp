#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#define _WIN32_WINNT 0x0A00
#include <windows.h>
#include <shlobj.h>
#include <shellapi.h>
#include <shlwapi.h>
#include <strsafe.h>
#include <compressapi.h>
#include <wrl.h>
#include <WebView2.h>
#include "assets.h"

using namespace Microsoft::WRL;
static HWND window;
static ComPtr<ICoreWebView2Environment> env;
static ComPtr<ICoreWebView2Controller> controller;
static ComPtr<ICoreWebView2> view;
static constexpr auto Home=L"https://home.lianchat.invalid/";
static constexpr auto XindaoLaunchUrl=L"https://home.lianchat.invalid/start";
static constexpr auto Local=L"https://local.lianchat.invalid/";
static constexpr auto Demo=L"https://demo.lianchat.invalid/";
static constexpr auto ReleaseInfo=L"https://api.github.com/repos/Dongqiyu829/LianChat/releases?per_page=15";
static constexpr auto ReleasePage=L"https://github.com/Dongqiyu829/LianChat/releases";
static constexpr auto NoticeRoot=L"https://notices.lianchat.invalid/";
static constexpr auto Title=L"信道";
static constexpr auto ClassName=L"LianChat.Desktop.v1";

struct Text {
    LPWSTR p=nullptr;
    ~Text(){ CoTaskMemFree(p); }
    Text()=default;
    Text(const Text&)=delete;
};

static HRESULT fail(PCWSTR message,HRESULT hr) {
    if(IsWindow(window)){
        wchar_t text[512];
        StringCchPrintfW(text,512,L"%s\n\n错误代码 0x%08X",message,static_cast<unsigned>(hr));
        MessageBoxW(window,text,Title,MB_ICONERROR);
        PostMessageW(window,WM_CLOSE,0,0);
    }
    return S_OK;
}
static void resize(bool minimized){
    static int previous=-1;
    if(controller){
        RECT rect;
        GetClientRect(window,&rect);
        controller->put_Bounds(rect);
        if(previous!=int(minimized)){
            previous=int(minimized);
            controller->put_IsVisible(!minimized);
            // Request trimming without suspending WebRTC or message synchronization.
            ComPtr<ICoreWebView2_19> memory;
            if(view && SUCCEEDED(view.As(&memory)))
                memory->put_MemoryUsageTargetLevel(minimized?COREWEBVIEW2_MEMORY_USAGE_TARGET_LEVEL_LOW:
                                                          COREWEBVIEW2_MEMORY_USAGE_TARGET_LEVEL_NORMAL);
        }
    }
}
static LRESULT CALLBACK proc(HWND h,UINT msg,WPARAM w,LPARAM l){
    switch(msg){
    case WM_GETMINMAXINFO:
        reinterpret_cast<MINMAXINFO*>(l)->ptMinTrackSize={660,500};
        return 0;
    case WM_DPICHANGED:{
        auto r=reinterpret_cast<RECT*>(l);
        SetWindowPos(h,nullptr,r->left,r->top,r->right-r->left,r->bottom-r->top,SWP_NOACTIVATE|SWP_NOZORDER);
        return 0;
    }
    case WM_SIZE: resize(w==SIZE_MINIMIZED);return 0;
    case WM_MOVE: if(controller)controller->NotifyParentWindowPositionChanged();break;
    case WM_SETFOCUS: if(controller)controller->MoveFocus(COREWEBVIEW2_MOVE_FOCUS_REASON_PROGRAMMATIC);return 0;
    case WM_APP+1: if(view)view->Navigate(Home);return 0;
    case WM_APP+2:
        if(reinterpret_cast<INT_PTR>(ShellExecuteW(h,L"open",ReleasePage,nullptr,nullptr,SW_SHOWNORMAL))<=32)
            MessageBoxW(h,L"无法打开默认浏览器。请手动访问\nhttps://github.com/Dongqiyu829/LianChat/releases",Title,MB_ICONINFORMATION);
        return 0;
    case WM_DESTROY: PostQuitMessage(0);return 0;
    }
    return DefWindowProcW(h,msg,w,l);
}

// Accept canonical site roots only. No credentials, paths, fragments or custom schemes.
static PCWSTR route(PCWSTR uri){
    if(!uri)return nullptr;
    constexpr auto loop=L"http://127.0.0.1:8818/";
    if(!wcsncmp(uri,loop,wcslen(loop)))return uri+wcslen(loop)-1;
    if(wcsncmp(uri,L"https://",8))return nullptr;
    PCWSTR path=wcschr(uri+8,L'/');
    if(!path||path<=uri+8||path-uri>268)return nullptr;
    for(auto p=uri+8;p<path;++p){
        if(!((*p>=L'a'&&*p<=L'z')||(*p>=L'0'&&*p<=L'9')||*p==L'.'||*p==L'-'||*p==L':'))return nullptr;
    }
    return path;
}
static bool hostIs(PCWSTR uri,PCWSTR path,PCWSTR root){
    size_t n=path-uri+1;
    return n==wcslen(root)&&!wcsncmp(uri,root,n);
}

static HRESULT respond(ICoreWebView2WebResourceRequestedEventArgs* args,const Asset* asset){
    ComPtr<IStream> stream;
    if(asset){
        HRSRC src=FindResourceW(nullptr,MAKEINTRESOURCEW(asset->resource),RT_RCDATA);
        DWORD packed=src?SizeofResource(nullptr,src):0;
        void* input=src?LockResource(LoadResource(nullptr,src)):nullptr;
        if(input&&packed&&asset->size<=2*1024*1024){
            DECOMPRESSOR_HANDLE decoder=nullptr;
            if(CreateDecompressor(asset->algorithm,nullptr,&decoder)){
                void* data=HeapAlloc(GetProcessHeap(),0,asset->size);
                SIZE_T count=0;
                if(data&&Decompress(decoder,input,packed,data,asset->size,&count)&&count==asset->size)
                    stream.Attach(SHCreateMemStream(static_cast<BYTE*>(data),asset->size));
                if(data)HeapFree(GetProcessHeap(),0,data);
                CloseDecompressor(decoder);
            }
        }
    }
    const bool checkPage=asset&&!wcscmp(asset->path,L"/release-check.html");
    wchar_t headers[1024];
    StringCchPrintfW(headers,1024,
      L"Content-Type: %s\r\nCache-Control: no-store\r\nX-Content-Type-Options: nosniff\r\n"
      L"Referrer-Policy: no-referrer\r\nPermissions-Policy: camera=(), microphone=(self), geolocation=()\r\n"
      L"Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' blob:; "
      L"media-src 'self' blob:; object-src 'none'; base-uri 'none'; form-action 'none'; %s\r\n",
      stream?asset->mime:L"text/plain",checkPage?
      L"connect-src https://api.github.com/repos/Dongqiyu829/LianChat/releases; frame-ancestors https: http://127.0.0.1:8818":
      L"connect-src 'self'; frame-ancestors 'none'; frame-src https://notices.lianchat.invalid/release-check.html");
    ComPtr<ICoreWebView2WebResourceResponse> response;
    HRESULT hr=env->CreateWebResourceResponse(stream.Get(),stream?200:403,stream?L"OK":L"Blocked",headers,&response);
    if(FAILED(hr)||FAILED(args->put_Response(response.Get())))return fail(L"无法加载内置资源。",E_FAIL);
    return S_OK;
}

static HRESULT resource(ICoreWebView2*,ICoreWebView2WebResourceRequestedEventArgs* args){
    ComPtr<ICoreWebView2WebResourceRequest> req;
    Text uri,method;
    COREWEBVIEW2_WEB_RESOURCE_CONTEXT context;
    if(FAILED(args->get_Request(&req))||FAILED(req->get_Uri(&uri.p))||FAILED(req->get_Method(&method.p))||
       FAILED(args->get_ResourceContext(&context)))return respond(args,nullptr);
    PCWSTR path=route(uri.p);
    if(!path||!method.p)return respond(args,nullptr);
    bool home=hostIs(uri.p,path,Home);
    bool notices=hostIs(uri.p,path,NoticeRoot);
    bool embedded=home||notices||hostIs(uri.p,path,Local)||hostIs(uri.p,path,Demo);
    bool get=!wcscmp(method.p,L"GET");
    // Only the built-in frame can ask for anonymous release metadata.
    if(get&&!wcscmp(uri.p,ReleaseInfo)&&(context==COREWEBVIEW2_WEB_RESOURCE_CONTEXT_FETCH||
                                        context==COREWEBVIEW2_WEB_RESOURCE_CONTEXT_XML_HTTP_REQUEST)){
        ComPtr<ICoreWebView2HttpRequestHeaders> headers;
        Text origin;
        if(SUCCEEDED(req->get_Headers(&headers))&&SUCCEEDED(headers->GetHeader(L"Origin",&origin.p))&&
           origin.p&&!wcscmp(origin.p,L"https://notices.lianchat.invalid"))return S_OK;
        return respond(args,nullptr);
    }
    if(!wcscmp(path,L"/release-check.html")&&!notices)return respond(args,nullptr);
    if(!embedded&&(context==COREWEBVIEW2_WEB_RESOURCE_CONTEXT_XML_HTTP_REQUEST||
                    context==COREWEBVIEW2_WEB_RESOURCE_CONTEXT_FETCH)){
        if(get&&(!wcscmp(path,L"/v1/info")||!wcscmp(path,L"/v1/ice")||!wcscmp(path,L"/integration/v1/services")||
                 !wcscmp(path,L"/v1/sync")||!wcsncmp(path,L"/v1/sync?",9)||!wcsncmp(path,L"/v1/files/",10)))return S_OK;
        if(!wcscmp(method.p,L"POST")&&(!wcscmp(path,L"/v1/register")||!wcscmp(path,L"/v1/rooms")||
                                     !wcscmp(path,L"/v1/send")))return S_OK;
    }
    if(get){
        if(!wcscmp(uri.p,XindaoLaunchUrl))path=L"/home.html";
        else if(!wcscmp(path,L"/"))path=home?L"/home.html":L"/index.html";
        for(const auto& a:assets)if(!wcscmp(path,a.path))return respond(args,&a);
    }
    return respond(args,nullptr);
}
static HRESULT navigate(ICoreWebView2*,ICoreWebView2NavigationStartingEventArgs* args){
    Text uri;
    args->get_Uri(&uri.p);
    PCWSTR path=route(uri.p);
    BOOL redirected=TRUE;
    args->get_IsRedirected(&redirected);
    if(!path||(wcscmp(path,L"/")&&wcscmp(uri.p,XindaoLaunchUrl))||redirected)return args->put_Cancel(TRUE);
    wchar_t title[350];
    PCWSTR name=hostIs(uri.p,path,Home)?L"测试版":!wcscmp(uri.p,Local)?L"本机文件助手":
                 !wcscmp(uri.p,Demo)?L"模拟聊天":uri.p;
    StringCchPrintfW(title,350,L"信道  ·  %s",name);
    SetWindowTextW(window,title);
    return S_OK;
}
static HRESULT permission(ICoreWebView2*,ICoreWebView2PermissionRequestedEventArgs* args){
    COREWEBVIEW2_PERMISSION_KIND kind;
    if(FAILED(args->get_PermissionKind(&kind))||kind!=COREWEBVIEW2_PERMISSION_KIND_MICROPHONE)
        return args->put_State(COREWEBVIEW2_PERMISSION_STATE_DENY);
    // Keep the built-in, per-origin microphone consent dialog.
    return args->put_State(COREWEBVIEW2_PERMISSION_STATE_DEFAULT);
}
static HRESULT keypress(ICoreWebView2Controller*,ICoreWebView2AcceleratorKeyPressedEventArgs* args){
    UINT vk=0;
    COREWEBVIEW2_KEY_EVENT_KIND kind;
    args->get_VirtualKey(&vk);
    args->get_KeyEventKind(&kind);
    if(vk=='H'&&GetKeyState(VK_CONTROL)<0&&GetKeyState(VK_SHIFT)<0&&kind==COREWEBVIEW2_KEY_EVENT_KIND_KEY_DOWN){
        args->put_Handled(TRUE);
        PostMessageW(window,WM_APP+1,0,0);
    }
    return S_OK;
}
static HRESULT crashed(ICoreWebView2*,ICoreWebView2ProcessFailedEventArgs* args){
    COREWEBVIEW2_PROCESS_FAILED_KIND kind;
    if(SUCCEEDED(args->get_ProcessFailedKind(&kind))&&
       (kind==COREWEBVIEW2_PROCESS_FAILED_KIND_BROWSER_PROCESS_EXITED||
        kind==COREWEBVIEW2_PROCESS_FAILED_KIND_RENDER_PROCESS_EXITED))
        return fail(L"窗口进程已退出，请重新打开信道。",E_FAIL);
    return S_OK;
}
static HRESULT openReleasePage(ICoreWebView2*,ICoreWebView2NewWindowRequestedEventArgs* args){
    args->put_Handled(TRUE);
    BOOL user=FALSE;
    Text requested;
    if(SUCCEEDED(args->get_IsUserInitiated(&user))&&user&&SUCCEEDED(args->get_Uri(&requested.p))&&
       requested.p&&!wcscmp(requested.p,ReleasePage)){
        // Never pass a remote URL, a download location, or any other parameter from the page.
        PostMessageW(window,WM_APP+2,0,0);
    }
    return S_OK;
}
#define REQUIRE(call) do{HRESULT result=(call); if(FAILED(result))return fail(L"窗口初始化失败，请检查 Microsoft Edge WebView2 运行时。",result);}while(false)
static HRESULT attach(HRESULT hr,ICoreWebView2Controller* c){
    if(!IsWindow(window))return S_OK;
    if(FAILED(hr)||!c)return fail(L"无法创建聊天窗口。",hr);
    controller=c;
    REQUIRE(c->get_CoreWebView2(&view));
    ComPtr<ICoreWebView2Settings> s;
    REQUIRE(view->get_Settings(&s));
    REQUIRE(s->put_AreDevToolsEnabled(FALSE));
    REQUIRE(s->put_AreDefaultContextMenusEnabled(FALSE));
    REQUIRE(s->put_IsWebMessageEnabled(FALSE));
    REQUIRE(s->put_AreHostObjectsAllowed(FALSE));
    REQUIRE(s->put_IsStatusBarEnabled(FALSE));
    ComPtr<ICoreWebView2Settings4> s4;
    REQUIRE(s.As(&s4));
    REQUIRE(s4->put_IsGeneralAutofillEnabled(FALSE));
    REQUIRE(s4->put_IsPasswordAutosaveEnabled(FALSE));
    EventRegistrationToken token{};
    REQUIRE(view->add_NavigationStarting(Callback<ICoreWebView2NavigationStartingEventHandler>(navigate).Get(),&token));
    REQUIRE(view->add_WebResourceRequested(Callback<ICoreWebView2WebResourceRequestedEventHandler>(resource).Get(),&token));
    // The older filter does not cover subresources in cross-origin frames.
    ComPtr<ICoreWebView2_22> filters;
    if(SUCCEEDED(view.As(&filters))){
        REQUIRE(filters->AddWebResourceRequestedFilterWithRequestSourceKinds(
            L"*",COREWEBVIEW2_WEB_RESOURCE_CONTEXT_ALL,COREWEBVIEW2_WEB_RESOURCE_REQUEST_SOURCE_KINDS_DOCUMENT));
    }else{
        REQUIRE(view->AddWebResourceRequestedFilter(L"*",COREWEBVIEW2_WEB_RESOURCE_CONTEXT_ALL));
    }
    REQUIRE(view->add_NewWindowRequested(Callback<ICoreWebView2NewWindowRequestedEventHandler>(openReleasePage).Get(),&token));
    REQUIRE(view->add_PermissionRequested(Callback<ICoreWebView2PermissionRequestedEventHandler>(permission).Get(),&token));
    REQUIRE(view->add_ProcessFailed(Callback<ICoreWebView2ProcessFailedEventHandler>(crashed).Get(),&token));
    REQUIRE(c->add_AcceleratorKeyPressed(Callback<ICoreWebView2AcceleratorKeyPressedEventHandler>(keypress).Get(),&token));
    resize(IsIconic(window)!=FALSE);
    REQUIRE(view->Navigate(XindaoLaunchUrl));
    return S_OK;
}
static HRESULT initialized(HRESULT hr,ICoreWebView2Environment* e){
    if(!IsWindow(window))return S_OK;
    if(FAILED(hr)||!e)return fail(L"无法启动 WebView2。请安装或修复 Microsoft Edge WebView2 Evergreen 运行时。",hr);
    env=e;
    REQUIRE(env->CreateCoreWebView2Controller(window,Callback<ICoreWebView2CreateCoreWebView2ControllerCompletedHandler>(attach).Get()));
    return S_OK;
}

int WINAPI wWinMain(HINSTANCE instance,HINSTANCE,LPWSTR,int show){
    SetDefaultDllDirectories(LOAD_LIBRARY_SEARCH_SYSTEM32|LOAD_LIBRARY_SEARCH_USER_DIRS);
    SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);
    HANDLE unique=CreateMutexW(nullptr,FALSE,L"Local\\LianChat.Desktop.v1");
    if(!unique)return 1;
    if(GetLastError()==ERROR_ALREADY_EXISTS){
        HWND first=nullptr;
        for(int i=0;!first&&i<40;i++){first=FindWindowW(ClassName,nullptr);if(!first)Sleep(50);}
        if(first){
            ShowWindowAsync(first,SW_RESTORE);
            SetForegroundWindow(first);
        }
        CloseHandle(unique);
        return 0;
    }
    if(FAILED(CoInitializeEx(nullptr,COINIT_APARTMENTTHREADED)))return 1;
    WNDCLASSW wc{};
    wc.hInstance=instance;
    wc.lpfnWndProc=proc;
    wc.hCursor=LoadCursorW(nullptr,IDC_ARROW);
    wc.hIcon=LoadIconW(instance,MAKEINTRESOURCEW(1));
    wc.hbrBackground=reinterpret_cast<HBRUSH>(COLOR_WINDOW+1);
    wc.lpszClassName=ClassName;
    if(!RegisterClassW(&wc))return 1;
    RECT area{};
    SystemParametersInfoW(SPI_GETWORKAREA,0,&area,0);
    int aw=area.right-area.left,ah=area.bottom-area.top;
    int width=MulDiv(1100,GetDpiForSystem(),96),height=MulDiv(755,GetDpiForSystem(),96);
    if(width>aw)width=aw;
    if(height>ah)height=ah;
    window=CreateWindowExW(0,ClassName,Title,WS_OVERLAPPEDWINDOW,area.left+(aw-width)/2,area.top+(ah-height)/2,
                            width,height,nullptr,nullptr,instance,nullptr);
    if(!window)return 1;
    ShowWindow(window,show);
    Text root;
    wchar_t folder[1024];
    if(FAILED(SHGetKnownFolderPath(FOLDERID_LocalAppData,KF_FLAG_CREATE,nullptr,&root.p))||
       FAILED(StringCchPrintfW(folder,1024,L"%s\\LianChat\\Windows\\Profile",root.p)))
        return fail(L"无法访问当前用户的本地数据目录。",E_FAIL);
    HRESULT hr=CreateCoreWebView2EnvironmentWithOptions(nullptr,folder,nullptr,
        Callback<ICoreWebView2CreateCoreWebView2EnvironmentCompletedHandler>(initialized).Get());
    if(FAILED(hr))fail(L"未能加载 Microsoft Edge WebView2。请从微软官网安装 Evergreen 运行时后重试。",hr);
    MSG msg{};
    while(GetMessageW(&msg,nullptr,0,0)>0){TranslateMessage(&msg);DispatchMessageW(&msg);}
    if(controller)controller->Close();
    view.Reset();
    controller.Reset();
    env.Reset();
    CoUninitialize();
    CloseHandle(unique);
    return 0;
}
