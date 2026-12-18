#import <AppKit/AppKit.h>
#import <UniformTypeIdentifiers/UniformTypeIdentifiers.h>

static NSArray<NSString *> *sourceExtensions(void) {
    return @[@"py", @"js", @"mjs", @"cjs", @"jsx", @"ts", @"tsx", @"cts", @"java", @"go"];
}

// Finder uses data-file declarations. A suffix like .ts may also name
// a video format. Only use a registered source declaration in that case.
static UTType *editorType(NSString *suffix) {
    UTType *type = [UTType typeWithFilenameExtension:suffix conformingToType:UTTypeData];
    if ([type conformsToType:UTTypeAudiovisualContent]) {
        type = [UTType typeWithFilenameExtension:suffix conformingToType:UTTypeSourceCode];
        if (type.dynamic) {
            return nil;
        }
    }
    return type;
}

static BOOL ensureEditor(NSWorkspace *workspace, NSURL *app, UTType *type, BOOL apply) {
    NSString *ext = type.preferredFilenameExtension.lowercaseString;
    if (!ext) {
        return NO;
    }
    BOOL markdown = [@[@"md", @"markdown"] containsObject:ext];
    // Go and some JS/TS variants can have only an extension-specific dynamic type.
    BOOL source = type.dynamic || [type conformsToType:UTTypeSourceCode];
    if (![type conformsToType:UTTypeData] ||
        [type conformsToType:UTTypeAudiovisualContent] ||
        (!markdown && (!source || ![sourceExtensions() containsObject:ext]))) {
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

    NSURL *updated = [workspace URLForApplicationToOpenContentType:type];
    return [updated.URLByResolvingSymlinksInPath isEqual:app.URLByResolvingSymlinksInPath];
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
        NSMutableSet *seen = [NSMutableSet set];
        NSArray *extensions = [sourceExtensions() arrayByAddingObjectsFromArray:@[@"md", @"markdown"]];
        for (NSString *suffix in extensions) {
            UTType *type = editorType(suffix);
            if (type && [seen containsObject:type]) {
                continue;
            }
            if (type) {
                [seen addObject:type];
            }
            if (!ensureEditor(NSWorkspace.sharedWorkspace, app, type, apply)) {
                fprintf(stderr, "Could not verify VS Code as the default for .%s\n", suffix.UTF8String);
                success = NO;
            }
        }
        return success ? 0 : 1;
    }
}
