# Local data

Photo Atlas reads selected folders. It does not need to upload your images. The browser connects to a server on 127.0.0.1 with a random URL. Keep that URL private. Do not forward the port.

The portable build stores file paths, hashes, dates, camera and GPS metadata in PhotoAtlasData/sources.sqlite in the selected PhotoAtlas folder (beside the Windows executable). Small previews are cached in PhotoAtlasData/thumbnails. Records and previews can remain after a source disappears. The saved snapshot uses relative paths. On each interactive portable launch, review the suggested folders before opening. If the selection is unchanged, the last snapshot can be reused. Refresh explicitly to update it. Only use your own trusted cache: file validation is not authentication or encryption. Source names appear in the dashboard and scan progress. These files are unencrypted. After closing the viewer you can remove sources.sqlite and thumbnails to clear the portable cache. The next launch rebuilds it.

Source runs use the normal per-user cache. Favourites and view settings stay in browser storage on that computer. Browser history and operating system traces may remain. Use only computers and drives you trust. Never share a used application directory, database, thumbnails or logs containing private paths.

The optional designer link opens the public GitHub repository without sending the dashboard referrer. Clicking it contacts GitHub. No external badge, font or tracking script is loaded for this credit.

Location suggestions are computed locally from existing metadata and passed to the local viewer in memory. The map shows them only when enabled. They are never saved to the source files, SQLite catalogue or thumbnail cache.

**Keep a backup of locations.sqlite.** Manual coordinates and labels are stored unencrypted in this file alongside sources.sqlite. They are user data. When clearing the cache, close the viewer and keep locations.sqlite. Deleting the entire data directory also deletes manual pins. Photo keys use file hashes and album keys use hashed folder identities. Only the local viewer receives pins for the current collection. Removing a pin removes its assignment, without guaranteeing forensic erasure. No source image or EXIF metadata is edited.
