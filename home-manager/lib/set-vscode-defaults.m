#import <AppKit/AppKit.h>
#import <UniformTypeIdentifiers/UniformTypeIdentifiers.h>

// Finder resolves a data-file type. An unconstrained extension lookup can
// return a competing declaration from another app for the same suffix.
static BOOL ensureEditor(NSWorkspace *workspace, NSURL *app, UTType *type, BOOL apply) {
    if (!type || type.dynamic || ![type conformsToType:UTTypeData] ||
        (![type isEqual:UTTypePythonScript] &&
         ![@[@"md", @"markdown"] containsObject:type.preferredFilenameExtension.lowercaseString])) {
        fprintf(stderr, "No specific Markdown or Python source type for this extension\n");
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
        BOOL success = ensureEditor(NSWorkspace.sharedWorkspace, app, UTTypePythonScript, apply);
        if (!success) {
            fprintf(stderr, "Could not verify VS Code as the default for .py\n");
        }
        NSMutableSet *seen = [NSMutableSet set];
        for (NSString *suffix in @[@"md", @"markdown"]) {
            UTType *type = [UTType typeWithFilenameExtension:suffix conformingToType:UTTypeData];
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
