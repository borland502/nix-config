#import <AppKit/AppKit.h>
#import <UniformTypeIdentifiers/UniformTypeIdentifiers.h>

static NSArray<NSString *> *sourceExtensions(void) {
    return @[@"py", @"js", @"mjs", @"cjs", @"jsx", @"ts", @"tsx", @"cts", @"mts", @"java", @"go",
             @"sh", @"zsh", @"bash", @"ksh", @"csh", @"tcsh", @"fish"];
}

static NSArray<NSString *> *jsonVariants(void) {
    return @[@"jsonc", @"json5", @"jsonl", @"jsonlines", @"ndjson", @"jsonld",
             @"geojson", @"topojson", @"jsonseq", @"json-seq"];
}

// Finder can select a transport stream for TypeScript files. Register both
// declarations. The AVCHD association covers .mts and .m2ts together.
static BOOL isTransportStream(UTType *type) {
    return [type isEqual:UTTypeMPEG2TransportStream] ||
           [type.identifier isEqualToString:@"public.avchd-mpeg-2-transport-stream"];
}

static BOOL ensureEditor(NSWorkspace *workspace, NSURL *app, UTType *type, BOOL apply) {
    NSString *ext = type.preferredFilenameExtension.lowercaseString;
    if (!ext) {
        return NO;
    }
    BOOL plist = [ext isEqualToString:@"plist"] && [type conformsToType:UTTypePropertyList];
    // Match the standard XML and JSON types exactly, never all their descendants.
    BOOL structured = [type isEqual:UTTypeXML] || [type isEqual:UTTypeJSON] ||
                      [jsonVariants() containsObject:ext];
    BOOL markdown = [@[@"md", @"markdown"] containsObject:ext];
    // Go and some JS/TS variants can have only an extension-specific dynamic type.
    BOOL source = [sourceExtensions() containsObject:ext] &&
                  (type.dynamic || [type conformsToType:UTTypeSourceCode]);
    if (![type conformsToType:UTTypeData] || !(structured || plist || markdown || source || isTransportStream(type))) {
        return NO;
    }

    NSURL *current = [workspace URLForApplicationToOpenContentType:type];
    if ([current.URLByResolvingSymlinksInPath isEqual:app.URLByResolvingSymlinksInPath]) {
        return YES;
    }
    if (!apply) {
        return NO;
    }

    __block BOOL finished = NO;
    __block NSError *failure = nil;
    [workspace setDefaultApplicationAtURL:app toOpenContentType:type completionHandler:^(NSError *error) {
        dispatch_async(dispatch_get_main_queue(), ^{
            failure = error;
            finished = YES;
        });
    }];

    // macOS may wait for user confirmation. Keep the main queue responsive.
    NSDate *deadline = [NSDate dateWithTimeIntervalSinceNow:90];
    while (!finished && deadline.timeIntervalSinceNow > 0) {
        [NSRunLoop.mainRunLoop runUntilDate:[NSDate dateWithTimeIntervalSinceNow:0.1]];
    }
    if (!finished || failure) {
        fprintf(stderr, "%s: %s\n", type.identifier.UTF8String,
                finished ? failure.localizedDescription.UTF8String : "registration timed out");
        return NO;
    }

    // Launch Services can still return the old binding after completion.
    // Retry only the lookup, never the change or its confirmation prompt.
    for (int attempt = 0; attempt < 30; ++attempt) {
        NSURL *updated = [workspace URLForApplicationToOpenContentType:type];
        if ([updated.URLByResolvingSymlinksInPath isEqual:app.URLByResolvingSymlinksInPath]) {
            return YES;
        }
        [NSRunLoop.mainRunLoop runUntilDate:[NSDate dateWithTimeIntervalSinceNow:0.1]];
    }
    return NO;
}

int main(int argc, const char **argv) {
    @autoreleasepool {
        if (argc != 3 || (strcmp(argv[1], "--check") && strcmp(argv[1], "--apply"))) {
            fprintf(stderr, "usage: set-vscode-defaults --check|--apply <VS Code app>\n");
            return 64;
        }
        NSURL *app = [NSURL fileURLWithPath:@(argv[2]) isDirectory:YES];
        if (![[NSBundle bundleWithURL:app].bundleIdentifier isEqualToString:@"com.microsoft.VSCode"]) {
            fprintf(stderr, "Visual Studio Code is unavailable at %s\n", argv[2]);
            return 1;
        }
        BOOL apply = !strcmp(argv[1], "--apply");
        BOOL success = YES;
        NSMutableOrderedSet<UTType *> *types = [NSMutableOrderedSet orderedSet];
        NSArray *extensions = [sourceExtensions() arrayByAddingObjectsFromArray:@[@"md", @"markdown"]];
        extensions = [extensions arrayByAddingObjectsFromArray:jsonVariants()];
        for (NSString *suffix in extensions) {
            UTType *type = [UTType typeWithFilenameExtension:suffix conformingToType:UTTypeData];
            if (!type) {
                fprintf(stderr, "Unknown file type for .%s\n", suffix.UTF8String);
                success = NO;
                continue;
            }
            [types addObject:type];
            if (isTransportStream(type)) {
                UTType *source = [UTType typeWithFilenameExtension:suffix conformingToType:UTTypeSourceCode];
                if (source && !source.dynamic) {
                    [types addObject:source];
                }
            }
        }
        [types addObject:UTTypeXML];
        [types addObject:UTTypeJSON];
        // Include XML, binary and legacy property lists with the .plist extension.
        [types addObject:UTTypePropertyList];
        [types addObjectsFromArray:[UTType typesWithTag:@"plist"
                                               tagClass:UTTagClassFilenameExtension
                                       conformingToType:UTTypePropertyList]];
        for (UTType *type in types) {
            if (!ensureEditor(NSWorkspace.sharedWorkspace, app, type, apply)) {
                fprintf(stderr, "Could not verify VS Code as the default for %s\n", type.identifier.UTF8String);
                success = NO;
            }
        }
        return success ? 0 : 1;
    }
}
