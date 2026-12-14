package com.jstevenperry.sportsnet.nba.config;

import com.jstevenperry.sportsnet.framework.config.AbstractSportsnetProperties;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SportsnetProperties extends AbstractSportsnetProperties {
    // NBA Properties
    @Value("${sportsnet.nba.uri}")
    private String sportsnetNbaUri;

    public String getSportsnetNbaUri() {
        return sportsnetNbaUri;
    }
}
