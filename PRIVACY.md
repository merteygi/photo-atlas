# Local data

Photo Atlas reads selected folders. It does not need to upload your images. The browser connects to a server on 127.0.0.1 with a random URL. Keep that URL private. Do not forward the port.

The portable build stores file paths, hashes, dates, camera and GPS metadata in PhotoAtlasData/sources.sqlite in the selected PhotoAtlas folder (beside the Windows executable). Small previews are cached in PhotoAtlasData/thumbnails. Records and previews can remain after a source disappears. The saved snapshot uses relative paths. Refresh explicitly to update it. Source names appear in the dashboard and scan progress. These files are unencrypted. After closing the viewer you can remove PhotoAtlasData to clear the portable cache. The next launch rebuilds it.

Source runs use the normal per-user cache. Favourites and view settings stay in browser storage on that computer. Browser history and operating system traces may remain. Use only computers and drives you trust. Never share a used application directory, database, thumbnails or logs containing private paths.

The optional designer link opens the public GitHub repository without sending the dashboard referrer. Clicking it contacts GitHub. No external badge, font or tracking script is loaded for this credit.

Location suggestions are computed locally from existing metadata and passed to the local viewer in memory. The map shows them only when enabled. They are never saved to the source files, SQLite catalogue or thumbnail cache.
