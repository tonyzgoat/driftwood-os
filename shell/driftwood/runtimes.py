"""Windows runtimes offered in Settings › Windows Apps (installed per bottle
by winetricks, only when the user asks). Each entry states what gets
downloaded, from where, roughly how big it is, and under which licence —
shown to the user *before* anything starts. None of these files ship on
the Driftwood ISO.
"""

RUNTIMES = [
    dict(id="corefonts", verbs=["corefonts"], name="Microsoft core fonts",
         what="Arial, Times New Roman, Courier New, Verdana and other classic web fonts.",
         source="Microsoft's original 2002 'Core fonts for the Web' installers (via SourceForge mirror)",
         size="~ 6 MB",
         licence="Microsoft Core Fonts EULA: free to download and use, not to redistribute. "
                 "That's why Driftwood downloads them on your request instead of shipping them."),
    dict(id="vcrun2022", verbs=["vcrun2022"], name="Visual C++ 2015–2022 runtime",
         what="The C/C++ libraries most modern Windows programs are built against.",
         source="Microsoft (aka.ms / download.visualstudio.microsoft.com)",
         size="~ 25 MB",
         licence="Microsoft Visual C++ Redistributable licence (proprietary, free of charge)."),
    dict(id="vcrun2010", verbs=["vcrun2010"], name="Visual C++ 2010 runtime",
         what="Needed by many older programs and games.",
         source="Microsoft", size="~ 10 MB",
         licence="Microsoft Visual C++ Redistributable licence (proprietary, free of charge)."),
    dict(id="dotnet48", verbs=["dotnet48"], name=".NET Framework 4.8",
         what="Microsoft's .NET runtime. Most .NET apps already run on the built-in wine-mono; "
              "install this only if an app refuses to start with Mono. Takes 10–30 minutes.",
         source="Microsoft (download.visualstudio.microsoft.com)", size="~ 120 MB download, ~ 600 MB on disk",
         licence="Microsoft .NET Framework licence (proprietary, free of charge). "
                 "Replaces wine-mono in that bottle."),
    dict(id="d3dx9", verbs=["d3dx9"], name="DirectX 9 extras (d3dx9)",
         what="Helper DLLs many DirectX 9 games expect.",
         source="Microsoft DirectX June 2010 redistributable", size="~ 100 MB download",
         licence="Microsoft DirectX End-User Runtime licence (proprietary, free of charge)."),
    dict(id="dxvk", verbs=["dxvk", "vkd3d"], name="DXVK + VKD3D-Proton (faster 3D)",
         what="Translates DirectX 9–12 to Vulkan. Much faster on GPUs with Vulkan support; "
              "useless without one (e.g. in a VM without GPU passthrough).",
         source="GitHub releases of doitsujin/dxvk and HansKristian-Work/vkd3d-proton",
         size="~ 10 MB", licence="zlib (DXVK) and LGPL-2.1 (VKD3D-Proton) — free software."),
]


def by_id(rid):
    for r in RUNTIMES:
        if r["id"] == rid:
            return r
    return None
