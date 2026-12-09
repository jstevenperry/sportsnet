package com.jstevenperry.sportsnet.nfl.util;

public class NflUtils {

    public static String toStandardTeamName(final String rawTeamName) {
        return switch (rawTeamName) {
            case "Washington Redskins", "Washington Football Team" -> "Washington Commanders";
            default -> rawTeamName;
        };
    }
}
