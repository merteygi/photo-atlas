# Local data

Photo Atlas reads selected folders. It does not need to upload your images. The browser connects to a server on 127.0.0.1 with a random URL. Keep that URL private. Do not forward the port.

The portable build stores file paths, hashes, dates, camera and GPS metadata in PhotoAtlasData/sources.sqlite beside the executable. Small previews are cached in PhotoAtlasData/thumbnails. Records and previews can remain after a source disappears. Drive letter changes may cause reindexing. These files are unencrypted. After closing the viewer you can remove PhotoAtlasData to clear the portable cache. The next launch rebuilds it.

Source runs use the normal per-user cache. Favourites and view settings stay in browser storage on that computer. Browser history and operating system traces may remain. Use only computers and drives you trust. Never share a used application directory, database, thumbnails or logs containing private paths.
